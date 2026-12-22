"""Read local Xbox achievement metadata or Epic installation manifests without network access."""
import argparse
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def snapshot(provider, games):
    return dict(provider=provider, source_platform=provider, source_kind="user_export",
                captured_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                completeness="partial", games=games)


def xbox(path):
    if Path(str(path) + "-wal").exists() or Path(str(path) + "-journal").exists():
        raise ValueError("Close Xbox before reading the cache.")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        rows = db.execute("SELECT key,value FROM AsyncCache WHERE scope='achievements'").fetchall()
    accounts = {}
    for key, raw in rows:
        match = re.fullmatch(r"(titleInfo|achievements|userStats)_([0-9]+)_([0-9]+)", key)
        if not match:
            continue
        kind, owner, title_id = match.groups()
        accounts.setdefault(owner, {}).setdefault(title_id, {})[kind] = json.loads(raw)
    active = [(owner, data) for owner, data in accounts.items()
              if any("achievements" in row or "userStats" in row for row in data.values())]
    if len(active) != 1:
        raise ValueError("Expected one Xbox account with activity. No profiles were combined.")
    owner, data = active[0]
    games = []
    for title_id, row in data.items():
        info = row.get("titleInfo", {})
        if str(info.get("titleId")) != title_id or not info.get("name"):
            continue
        stats = row.get("userStats", [])
        achievements = row.get("achievements", [])
        if not stats and not achievements:
            continue
        minutes = None
        for stat in stats:
            if str(stat.get("xuid")) != owner:
                raise ValueError("Mixed Xbox accounts")
            if stat.get("name") == "MinutesPlayed" and stat.get("type") == "Integer":
                value = str(stat.get("value", ""))
                if re.fullmatch(r"[0-9]{1,15}", value):
                    minutes = int(value)
        game = dict(external_id=title_id, title=info["name"], playtime_minutes=minutes)
        if achievements:
            unique = {}
            for entry in achievements:
                if str(entry["title"]["id"]) != title_id or not isinstance(entry["isUnlocked"], bool):
                    raise ValueError("Inconsistent achievement metadata")
                unique[str(entry["id"])] = entry
            unlocked = [a for a in unique.values() if a["isUnlocked"] and not a.get("isRevoked")]
            game.update(achievements_total=len(unique), achievements_unlocked=len(unlocked),
                        unlock_dates=[a["timeUnlocked"] for a in unlocked if a.get("timeUnlocked")])
        games.append(game)
    return snapshot("xbox", games)


def epic(directory, *, manifests=None):
    games = {}
    for path in directory.glob("*.item") if manifests is None else manifests:
        record = json.loads(path.read_text(encoding="utf-8-sig"))
        if record.get("bIsIncompleteInstall") or record.get("bIsApplication") is False:
            continue
        namespace = record.get("CatalogNamespace")
        item = record.get("CatalogItemId")
        if not namespace or not item or not record.get("DisplayName"):
            continue
        key = f"{namespace}:{item}"
        game = dict(external_id=key, title=record["DisplayName"], playtime_minutes=None)
        # Galaxy's Epic integration identifies a game by Epic's AppName, while
        # our local manifests have historically used CatalogNamespace:CatalogItemId.
        # Keep the existing ID. Export only a well-formed public product alias.
        app_name = record.get("AppName")
        if (isinstance(app_name, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,128}", app_name)
                and re.fullmatch(r"[A-Za-z0-9._-]{1,128}:[A-Za-z0-9._-]{1,128}", key)):
            game["app_name"] = app_name
        previous = games.get(key)
        if previous is not None and previous.get("app_name") != game.get("app_name"):
            game.pop("app_name", None)  # Conflicting local manifests are not alias proof.
        games[key] = game
    return snapshot("epic", list(games.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=["xbox", "epic"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.provider == "xbox":
        path = Path(os.environ["LOCALAPPDATA"]) / "Packages/Microsoft.GamingApp_8wekyb3d8bbwe/LocalState/AsyncCache.db"
        result = xbox(path)
    else:
        directory = Path(os.environ["PROGRAMDATA"]) / "Epic/EpicGamesLauncher/Data/Manifests"
        try:
            manifests = [p for p in directory.iterdir() if p.suffix.lower() == ".item" and p.is_file()]
        except (FileNotFoundError, NotADirectoryError):
            raise SystemExit(10) from None
        if not manifests:
            # Local installation evidence only; never infer empty account/zero playtime.
            raise SystemExit(11)
        result = epic(directory, manifests=manifests)
        if not result["games"]:
            raise SystemExit(12)
    if not result["games"]:
        raise SystemExit("No usable local records. No file generated.")
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
    print("Exported", len(result["games"]), "titles")
