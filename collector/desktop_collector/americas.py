"""Read the launcher's saved GTA VI total. No network, backups or process tracking."""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath

MAX_BYTES = 4 * 1024 * 1024
MAX_SECONDS = 2**53 - 1  # Same exact-integer range as the in-browser reader.
MISSING, NO_COUNTER, INVALID, CHANGED = 3, 4, 5, 6


class SourceError(ValueError):
    """Fixed messages only: never put a path, runner name, or config value in logs."""

    def __init__(self, code: int):
        self.code = code
        super().__init__({
            MISSING: "Current Americas config.json not found.",
            NO_COUNTER: "No recorded Americas play time yet.",
            INVALID: "Unsupported or unreadable Americas config.json.",
            CHANGED: "Americas config.json changed during the read; retry.",
        }[code])


def _unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise SourceError(INVALID)
        obj[key] = value
    return obj


def _invalid_constant(_):
    raise SourceError(INVALID)


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def snapshot(path: Path | None = None):
    if path is None:
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            raise SourceError(MISSING)
        path = Path(local) / "AmericasLauncher" / "config.json"

    # Accept only the selected current file; do not try a backup, inspect the
    # installation, traverse other profiles or resolve launcher-controlled paths.
    path = Path(path)
    if path.name.casefold() != "config.json" or PureWindowsPath(path).drive.startswith("\\\\"):
        raise SourceError(INVALID)
    try:
        before = path.stat()
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise SourceError(INVALID)
        with path.open("rb") as source:
            opened = os.fstat(source.fileno())
            if _identity(opened) != _identity(before):
                raise SourceError(CHANGED)
            raw = source.read(MAX_BYTES + 1)
            if (len(raw) != opened.st_size or _identity(os.fstat(source.fileno())) != _identity(opened)
                    or _identity(path.stat()) != _identity(opened)):
                raise SourceError(CHANGED)
        if len(raw) > MAX_BYTES:
            raise SourceError(INVALID)
        config = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs,
                            parse_constant=_invalid_constant)
        # Milliseconds without float rounding: reopening the same config produces
        # the same capture. It is the file's save time, NOT someone's last session.
        seconds, nanos = divmod(opened.st_mtime_ns, 1_000_000_000)
        timestamp = datetime.fromtimestamp(seconds, timezone.utc).replace(microsecond=nanos // 1000)
    except SourceError:
        raise
    except FileNotFoundError:
        raise SourceError(MISSING) from None
    except (OSError, ValueError, OverflowError, RecursionError):
        raise SourceError(INVALID) from None

    if not isinstance(config, dict):
        raise SourceError(INVALID)
    counters = config.get("PlayTime")
    if counters is None or counters == {}:
        raise SourceError(NO_COUNTER)
    if not isinstance(counters, dict):
        raise SourceError(INVALID)

    total = 0
    for entry in counters.values():
        value = entry.get("Seconds") if isinstance(entry, dict) else None
        if type(value) is not int or not 0 <= value <= MAX_SECONDS - total:
            # A partial sum would silently under-report play time.
            raise SourceError(INVALID)
        total += value

    return {
        "provider": "americas", "source_platform": "americas", "source_kind": "user_export",
        "captured_at": timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "completeness": "partial",
        "games": [{"external_id": "gta-vi", "title": "Grand Theft Auto VI", "playtime_minutes": total // 60}],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--config", type=Path, help="Explicit path to the current local config.json (including portable mode).")
    args = parser.parse_args()
    try:
        result = snapshot(args.config)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
    except SourceError as error:
        print(str(error), file=sys.stderr)
        return error.code
    except OSError:
        print("Could not create a new export file.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
