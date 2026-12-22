"""Versioned, offline transfer file. Only allow-listed observations leave staging."""
from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4

FORMAT = "player-archive-bundle"
VERSION = 1
SOURCES = ("hydra", "gog", "xbox", "epic", "americas")
MAX_SNAPSHOT_BYTES = 300_000
MAX_BUNDLE_BYTES = 1_510_000
MAX_SAFE = 2**53 - 1
UTC_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)")
DATE_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?(?:Z|[+-][0-9]{2}:[0-9]{2})")
BASE_KEYS = {"provider", "source_platform", "source_kind", "captured_at", "completeness", "games"}
EXTRA = {"hydra": {"favorite"}, "gog": {"my_rating"}, "xbox": {"achievements_total", "achievements_unlocked", "unlock_dates"}, "epic": {"app_name"}, "americas": set()}
EPIC_APP_NAME = re.compile(r"[A-Za-z0-9._-]{1,128}")
EPIC_CATALOG_ID = re.compile(r"[A-Za-z0-9._-]{1,128}:[A-Za-z0-9._-]{1,128}")


@dataclass(frozen=True)
class EpicGalaxyFallback:
    """Local receipt only; the fallback uses a regular partial Galaxy snapshot."""
    games: int


class InvalidSnapshot(ValueError):
    """Fixed error: don't leak a source row, local path or OS diagnostics."""


def need(ok):
    if not ok:
        raise InvalidSnapshot("Некорректный снимок источника; данные не изменены.")


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def number(value):
    return type(value) is int and 0 <= value <= MAX_SAFE


def text_value(value, cap):
    # Reject filesystem locations, URLs and control characters without blocking
    # ordinary title punctuation such as NieR:Automata or F/A-18.
    return (isinstance(value, str) and bool(value.strip()) and len(value.encode("utf-16-le")) // 2 <= cap
            and not re.search(r"[\x00-\x1f\x7f\\]|://|(^|[\s(])(?:[A-Za-z]:/|/|~/)", value))


def instant(value, pattern):
    need(isinstance(value, str) and pattern.fullmatch(value))
    try:
        # Python 3.10 does not accept a bare Z or 7+ fractional digits.
        value = re.sub(r"(\.[0-9]{6})[0-9]+", r"\1", value)
        value = re.sub(r"\.([0-9]{1,5})(?=[Z+-])", lambda m: "." + m[1].ljust(6, "0"), value)
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        raise InvalidSnapshot("Некорректная дата снимка.") from None


def clean_snapshot(provider, raw):
    """Validate the producer's public schema. No generic config passthrough."""
    need(provider in SOURCES and type(raw) is dict and raw.get("provider") == provider)
    need(set(raw) <= (BASE_KEYS | ({"skipped"} if provider == "gog" else set())))
    captured = instant(raw.get("captured_at"), UTC_STAMP)
    completeness = raw.get("completeness", "partial")
    need(completeness in ("partial", "complete"))
    need(raw.get("source_platform", provider) == provider)
    need(raw.get("source_kind", "user_export") == "user_export")
    games = raw.get("games")
    need(type(games) is list and 1 <= len(games) <= 2000)
    out = {"provider": provider, "captured_at":raw["captured_at"], "completeness":completeness, "games":[]}
    if provider != "gog":
        out.update(source_platform=provider, source_kind="user_export")
    if "skipped" in raw:
        need(number(raw["skipped"]))
        out["skipped"] = raw["skipped"]
    id_key = "release_key" if provider == "gog" else "external_id"
    seen = set()
    for game in games:
        need(type(game) is dict and set(game) <= ({id_key,"title","playtime_minutes"} | EXTRA[provider]))
        identity, title, minutes = game.get(id_key), game.get("title"), game.get("playtime_minutes")
        need(text_value(identity, 1024) and "/" not in identity and text_value(title, 300))
        identity, title = identity.strip(), title.strip()
        need(identity not in seen and (minutes is None or number(minutes)))
        seen.add(identity)
        if provider == "gog":
            need(re.fullmatch(r"(?:gog|steam|epic|uplay|xboxone)_.+", identity))
        if provider == "epic":
            need(minutes is None)  # Manifests provide ownership, never hours.
        if provider == "americas":
            need(len(games) == 1 and identity == "gta-vi" and title == "Grand Theft Auto VI" and number(minutes) and completeness == "partial")
        item = {id_key:identity, "title":title, "playtime_minutes":minutes}
        if "app_name" in game:
            app_name = game["app_name"]
            need(provider == "epic" and isinstance(app_name, str) and
                 EPIC_APP_NAME.fullmatch(app_name) and EPIC_CATALOG_ID.fullmatch(identity))
            item["app_name"] = app_name
        if "my_rating" in game:
            value = game["my_rating"]
            need(value is None or (type(value) is int and 1 <= value <= 5))
            item["my_rating"] = value
        if "favorite" in game:
            need(type(game["favorite"]) is bool)
            item["favorite"] = game["favorite"]
        if provider == "xbox" and any(k in game for k in EXTRA["xbox"]):
            total, unlocked = game.get("achievements_total"), game.get("achievements_unlocked")
            dates = game.get("unlock_dates", [])
            need(number(total) and number(unlocked) and unlocked <= total and type(dates) is list and len(dates) <= unlocked)
            need(all(instant(d, DATE_STAMP) <= captured for d in dates))
            item.update(achievements_total=total, achievements_unlocked=unlocked, unlock_dates=dates)
        out["games"].append(item)
    need(len(encode(out)) <= MAX_SNAPSHOT_BYTES)
    return out


def _unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        need(key not in obj)
        obj[key] = value
    return obj


def collect_to_bundle(collector, providers, output_root, **opts):
    """Run existing adapters once; nothing permanent for an all-failure run.

    Returns (final Path or None, per-provider count or local diagnostic).
    The single file contains sanitized snapshots or generic unavailable markers,
    never diagnostics, source paths, database dumps or raw launcher configs.
    """
    sources = list(dict.fromkeys(providers))
    if not sources or any(p not in SOURCES for p in sources):
        raise ValueError("Выбери хотя бы один поддерживаемый локальный источник.")
    rows, results = [], {}
    with tempfile.TemporaryDirectory(prefix="pa-snapshots-") as stage:
        folder, source_results = collector(sources, Path(stage), **opts)
        folder = Path(folder)
        need(folder.resolve().is_relative_to(Path(stage).resolve()))
        fallback = source_results.get("epic") if "epic" in sources else None
        if not isinstance(fallback, EpicGalaxyFallback):
            fallback = None
        # Epic-only fallback may contribute an additional, Epic-only Galaxy entry.
        # Do not advertise a second Epic snapshot with different provenance.
        snapshot_sources = sources + (["gog"] if fallback and "gog" not in sources else [])
        for provider in snapshot_sources:
            if provider == "epic" and fallback:
                continue
            result = source_results.get(provider)
            unavailable = {"provider":provider, "status":"unavailable"}
            if type(result) is not int or result < 1:
                rows.append(unavailable)
                results[provider] = result if isinstance(result, str) else "Данные источника недоступны."
                continue
            try:
                file = folder / (provider + ".json")
                need(not file.is_symlink() and file.is_file())
                with file.open("rb") as reader:
                    data = reader.read(MAX_SNAPSHOT_BYTES + 1)
                need(0 < len(data) <= MAX_SNAPSHOT_BYTES)
                raw = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique_pairs)
                snap = clean_snapshot(provider, raw)
                need(len(snap["games"]) == result)
                if provider == "gog" and fallback and "gog" not in sources:
                    need(all(g["release_key"].startswith("epic_") and "my_rating" not in g for g in snap["games"]))
            except (OSError, ValueError, UnicodeError, RecursionError, OverflowError):
                rows.append(unavailable)
                results[provider] = "Неверный или слишком большой снимок. Остальные источники не затронуты."
            else:
                rows.append({"provider":provider,"status":"ok","snapshot":snap})
                results[provider] = result
        if fallback:
            galaxy_entry = next((row for row in rows if row["provider"] == "gog" and row["status"] == "ok"), None)
            epic_count = sum(g["release_key"].startswith("epic_") for g in galaxy_entry["snapshot"]["games"]) if galaxy_entry else 0
            if epic_count > 0 and epic_count == fallback.games:
                results["epic"] = fallback
            else:
                rows.append({"provider":"epic", "status":"unavailable"})
                results["epic"] = "Частичный кэш Epic через GOG Galaxy не прошёл проверку."
                if "gog" not in sources:
                    rows = [row for row in rows if row["provider"] != "gog"]
                    results.pop("gog", None)
    if not any(row["status"] == "ok" for row in rows):
        return None, results
    content = encode({"format":FORMAT, "version":VERSION, "sources":rows}) + b"\n"
    need(len(content) <= MAX_BUNDLE_BYTES)
    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    suffix = uuid4().hex
    target = root / ("player-archive-" + suffix + ".json")
    tmp = root / (".archive-" + suffix + ".part")
    try:
        with tmp.open("xb") as writer:
            writer.write(content)
            writer.flush()
            os.fsync(writer.fileno())
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target, results

