"""Export just the selected Galaxy library, preserving per-release origins."""
import argparse
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

GALAXY_PLATFORMS = ("gog", "steam", "epic", "uplay", "xboxone")


class GalaxySelectionError(ValueError):
    """Fixed diagnostic. Never carries a local path, account ID, or record."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__({
            "no_library": "No matching Galaxy library.",
            "choice_required": "Select exactly one Galaxy library.",
            "cancelled": "Galaxy library selection cancelled.",
            "bad_choice": "Invalid Galaxy library selection.",
            "indistinguishable": "Cannot distinguish those Galaxy libraries without a unique linked platform.",
        }[reason])


def galaxy_path():
    return Path(os.environ["PROGRAMDATA"]) / "GOG.com/Galaxy/storage/galaxy-2.0.db"


def _snapshot_state(path):
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")):
        raise ValueError("Close Galaxy before collecting the library.")
    stat = path.stat()
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)


@contextmanager
def _read_only(path):
    path = Path(path).resolve()
    before = _snapshot_state(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        yield db
        if _snapshot_state(path) != before:
            raise ValueError("Galaxy library changed while being read. Close Galaxy and retry.")


def _owner_rows(db, linked_platform):
    if linked_platform is not None and linked_platform not in GALAXY_PLATFORMS:
        raise ValueError("Unknown linked Galaxy platform.")
    # All counts are for the whole candidate library. A supplied prefix only
    # identifies candidate owners; it is not an output filter.
    columns = ", ".join(
        "SUM(CASE WHEN instr(releaseKey, ? || '_')=1 AND length(releaseKey)>length(?)+1 THEN 1 ELSE 0 END)"
        for _ in GALAXY_PLATFORMS
    )
    params = tuple(p for platform in GALAXY_PLATFORMS for p in (platform, platform))
    return db.execute(
        f"""SELECT userId, COUNT(*), {columns}
            FROM LibraryReleases
            WHERE userId IS NOT NULL AND length(trim(CAST(userId AS TEXT)))>0
            GROUP BY userId
            HAVING ? IS NULL OR
              SUM(CASE WHEN instr(releaseKey, ? || '_')=1 AND length(releaseKey)>length(?)+1 THEN 1 ELSE 0 END)>0
            ORDER BY COUNT(*) DESC, userId""",
        (*params, linked_platform, linked_platform, linked_platform),
    ).fetchall()


def _descriptions(rows):
    # The user-selectable index is meaningful only in this read operation.
    return tuple(
        {"releases": count, "sources": dict(zip((*GALAXY_PLATFORMS, "other"), (*platform_counts, count - sum(platform_counts))))}
        for _, count, *platform_counts in rows
    )


def inspect_galaxy(path: Path, linked_platform: str | None = None):
    """Read only anonymous library counts, never IDs or game records."""
    with _read_only(path) as db:
        return _descriptions(_owner_rows(db, linked_platform))


def galaxy(path: Path, linked_platform: str | None = None, *, choose_library=None,
           only_epic=False, confirm_library=False):
    """Export a proven single owner, or ask explicitly among anonymous candidates.

    choose_library(candidates) returns a 1-based selection or None to skip.
    No choices or owner IDs leave the local collector. An Epic-only fallback
    reads only the selected owner's Epic releases, not their other records.
    """
    with _read_only(path) as db:
        owners = _owner_rows(db, linked_platform)
        if only_epic:
            owners = [row for row in owners if row[2 + GALAXY_PLATFORMS.index("epic")] > 0]
        if not owners:
            raise GalaxySelectionError("no_library")
        selected = 0
        if len(owners) > 1 or confirm_library:
            if choose_library is None:
                raise GalaxySelectionError("choice_required")
            choice = choose_library(_descriptions(owners))
            if choice is None:
                raise GalaxySelectionError("cancelled")
            if type(choice) is not int or not 1 <= choice <= len(owners):
                raise GalaxySelectionError("bad_choice")
            selected = choice - 1
            if sum(candidate[1:] == owners[selected][1:] for candidate in owners) != 1:
                raise GalaxySelectionError("indistinguishable")
        rows = db.execute("""
            SELECT l.releaseKey, title.value, t.minutesInGame, rating.value
            FROM LibraryReleases l
            JOIN GamePieces title ON title.userId=l.userId AND title.releaseKey=l.releaseKey
              AND title.gamePieceTypeId=(SELECT id FROM GamePieceTypes WHERE type='title')
            LEFT JOIN GameTimes t ON t.userId=l.userId AND t.releaseKey=l.releaseKey
            LEFT JOIN GamePieces rating ON rating.userId=l.userId AND rating.releaseKey=l.releaseKey
              AND rating.gamePieceTypeId=(SELECT id FROM GamePieceTypes WHERE type='myRating')
            WHERE l.userId=? AND (?=0 OR instr(l.releaseKey, 'epic_')=1)
            ORDER BY l.releaseKey
        """, (owners[selected][0], int(only_epic))).fetchall()
    games = {}
    skipped = 0
    for key, raw_title, minutes, raw_rating in rows:
        prefix, _, external_id = key.partition("_")
        if prefix not in GALAXY_PLATFORMS or not external_id:
            skipped += 1
            continue
        title = json.loads(raw_title).get("title")
        if not isinstance(title, str) or not title.strip():
            skipped += 1
            continue
        if minutes is not None and (type(minutes) is not int or minutes < 0):
            raise ValueError("Unsupported duration in Galaxy")
        # A zero in the Epic mirror can be an unpopulated cache counter.
        # Neither an absent GameTimes row nor that default proves zero hours.
        if prefix == "epic" and minutes == 0:
            minutes = None
        game = dict(release_key=key, title=title.strip(), playtime_minutes=minutes)
        if raw_rating and not only_epic:
            rating = json.loads(raw_rating).get("myRating")
            if rating is not None and (type(rating) is not int or not 1 <= rating <= 5):
                raise ValueError("Unsupported Galaxy rating")
            game["my_rating"] = rating
        if key in games and game != games[key]:
            raise ValueError("Conflicting metadata for the same Galaxy release")
        games[key] = game
    return dict(provider="gog", completeness="partial", skipped=skipped, games=list(games.values()),
                captured_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--linked-platform", choices=GALAXY_PLATFORMS)
    args = parser.parse_args()
    result = galaxy(galaxy_path(), args.linked_platform)
    if not result["games"]:
        raise SystemExit("Empty library. No file generated.")
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
    print("Exported", len(result["games"]), "releases. Skipped", result["skipped"])
