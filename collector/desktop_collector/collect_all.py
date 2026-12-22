"""One-shot local Player Archive export. Explicit platform selection; no network."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

PROVIDERS = ("hydra", "gog", "xbox", "epic", "americas")
COLLECTORS = Path(__file__).resolve().parent


def _pick_local(labels, *, enter_confirms=False):
    """Offer numbered local choices. Enter confirms only a sole, displayed candidate."""
    for index, label in enumerate(labels, 1):
        print(f"  {index}. {label}")
    allowed = {str(n): n for n in range(1, len(labels) + 1)}
    prompt = ("Enter — подтвердить эту библиотеку, 0 — пропустить источник: " if enter_confirms else
              "Номер (Enter или 0, чтобы пропустить источник): ")
    while True:
        try:
            answer = input(prompt).strip()
        except EOFError:
            return None
        if answer == "":
            return 1 if enter_confirms else None
        if answer == "0":
            return None
        if answer in allowed:
            return allowed[answer]
        print("Введи 1 или нажми Enter для выбора; 0 — пропустить." if enter_confirms else
              "Такого номера нет. Выбери номер из списка или нажми Enter.")


def _hydra_candidates(appdata):
    if not appdata:
        return []
    choices = []
    for label, name in (("Hydra (hydralauncher)", "hydralauncher"),
                        ("Hydra Native (hydralauncher-native)", "hydralauncher-native")):
        path = Path(appdata) / name / "hydra-db"
        try:
            current = path / "CURRENT"
            if not current.is_symlink() and current.is_file() and any(
                p.name[9:].isascii() and p.name[9:].isdigit() and not p.is_symlink() and p.is_file()
                for p in path.glob("MANIFEST-*")
            ):
                choices.append((label, path))
        except OSError:
            # The JS reader performs authoritative validation and reports inability to read.
            pass
    return choices


def _ask_galaxy_library(candidates, *, epic_only=False, epic_fallback=False):
    platforms = (("gog", "GOG"), ("steam", "Steam"), ("epic", "Epic"),
                 ("uplay", "Ubisoft"), ("xboxone", "Xbox"), ("other", "другие"))
    labels = []
    for entry in candidates:
        counts = entry["sources"]
        details = ", ".join(f"{name}: {counts[key]}" for key, name in platforms if counts.get(key))
        labels.append(f"Записей: {entry['releases']}" + (f" ({details})" if details else ""))
    if epic_only:
        print("Epic: установленные игры не найдены. Можно добавить частичный кэш Epic из своей библиотеки GOG Galaxy.")
        print("Другие игры Galaxy не попадут в экспорт.")
    elif epic_fallback:
        print("GOG Galaxy: выбери свою библиотеку. Манифесты Epic не найдены, поэтому у выбранной библиотеки будет взят и частичный кэш Epic.")
        print("Библиотеки не объединяются. Если пропустить источник, GOG Galaxy и кэш Epic не попадут в экспорт.")
    else:
        print("GOG Galaxy: найдено несколько библиотек. Выбери свою по составу. Они не будут объединены.")
    return _pick_local(labels, enter_confirms=len(labels) == 1 and (epic_only or epic_fallback))


def _read_galaxy(linked_platform, *, interactive=False, epic_only=False, epic_fallback=False):
    if __package__:
        from .galaxy import GalaxySelectionError, galaxy, galaxy_path
    else:
        from galaxy import GalaxySelectionError, galaxy, galaxy_path
    try:
        def choose(choices):
            return _ask_galaxy_library(choices, epic_only=epic_only, epic_fallback=epic_fallback)
        return galaxy(galaxy_path(), linked_platform, choose_library=choose if interactive else None,
                      only_epic=epic_only, confirm_library=interactive and (epic_only or epic_fallback))
    except GalaxySelectionError as error:
        raise ValueError({
            "no_library": "В выбранном источнике Galaxy не найдено библиотеки.",
            "choice_required": "Нужно выбрать одну библиотеку GOG Galaxy.",
            "cancelled": "Выбор библиотеки GOG Galaxy пропущен. Прежние данные не изменены.",
            "bad_choice": "Не удалось подтвердить выбор библиотеки GOG Galaxy.",
            "indistinguishable": "Библиотеки GOG Galaxy одинаковы по составу. Импорт пропущен, чтобы не объединить профили.",
        }.get(error.reason, "Не удалось определить библиотеку GOG Galaxy.")) from None
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError) as error:
        if isinstance(error, ValueError) and ("close" in str(error).lower() or "changed" in str(error).lower()):
            raise ValueError("Закрой GOG Galaxy и повтори сбор: база открыта или изменилась.") from None
        raise ValueError("Не удалось прочитать локальную базу GOG Galaxy. Прежние данные не изменены.") from None


def _write_snapshot(output, payload):
    with output.open("x", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)


def _collect_galaxy_interactive(output, linked_platform, *, epic_fallback=False):
    _write_snapshot(output, _read_galaxy(linked_platform, interactive=True, epic_fallback=epic_fallback))


def _epic_count(payload):
    return sum(isinstance(game.get("release_key"), str) and game["release_key"].startswith("epic_")
               for game in payload["games"])


def _epic_fallback(folder, results, requested, linked_platform, *, interactive, opt_in):
    if __package__:
        from .archive_bundle import EpicGalaxyFallback, clean_snapshot
    else:
        from archive_bundle import EpicGalaxyFallback, clean_snapshot
    if not interactive and not (opt_in and linked_platform):
        return
    output = folder / "gog.json"
    if "gog" in requested:
        # The user selected this source already. Never open a second owner/library
        # after a cancelled, failed or empty Galaxy selection.
        if type(results.get("gog")) is not int:
            return
        try:
            with output.open(encoding="utf-8-sig") as file:
                known = clean_snapshot("gog", json.load(file))
        except (OSError, ValueError, UnicodeError, RecursionError, OverflowError):
            return
        if count := _epic_count(known):
            results["epic"] = EpicGalaxyFallback(count)
        return
    try:
        # Explicit local prompt, including when there is a single candidate.
        # Unattended mode needs a uniquely identifying linked platform and opt-in.
        partial = clean_snapshot("gog", _read_galaxy(linked_platform, interactive=interactive, epic_only=True))
        _write_snapshot(output, partial)
        results["gog"] = len(partial["games"])
        results["epic"] = EpicGalaxyFallback(_epic_count(partial))
    except (OSError, ValueError, UnicodeError, RecursionError, OverflowError):
        output.unlink(missing_ok=True)
        results["epic"] = "Локальный кэш Epic через GOG Galaxy недоступен или не выбран. Другие игры не затронуты."


def collect(providers, output_root, *, hydra_db=None, galaxy_platform=None, americas_config=None,
            interactive=False, epic_galaxy_fallback=False):
    if not providers or any(provider not in PROVIDERS for provider in providers):
        raise ValueError("Выбери хотя бы одну платформу из списка.")
    output_root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="player-archive-", dir=output_root))
    results = {}
    epic_manifest_unavailable = False
    ordered = list(dict.fromkeys(providers))
    if "epic" in ordered and "gog" in ordered and ordered.index("epic") > ordered.index("gog"):
        # Check the native Epic adapter before asking which Galaxy library to use.
        # The final bundle and console still follow the requested source order.
        ordered.remove("epic")
        ordered.insert(ordered.index("gog"), "epic")
    for provider in ordered:
        output = folder / f"{provider}.json"
        if provider == "hydra":
            portable_node = COLLECTORS.parent / "node.exe"
            node = str(portable_node) if portable_node.is_file() else shutil.which("node")
            if not node:
                results[provider] = "Для Hydra нужен Node.js 18+ x64."
                continue
            command = [node, str(COLLECTORS / "hydra_leveldb_reader.mjs"), "--output", str(output)]
            selected_db = hydra_db
            if interactive and selected_db is None:
                candidates = _hydra_candidates(os.environ.get("APPDATA"))
                if len(candidates) > 1:
                    print("Hydra: найдены две базы. Выбери ту версию лаунчера, которой пользуешься. Базы не объединяются.")
                    choice = _pick_local([label for label, _ in candidates])
                    if choice is None:
                        results[provider] = "Выбор базы Hydra пропущен. Прежние данные не изменены."
                        continue
                    selected_db = candidates[choice - 1][1]
            if selected_db is not None:
                command += ["--db", str(selected_db)]
        elif provider == "gog":
            command = [sys.executable, str(COLLECTORS / "galaxy.py"), str(output)]
            if galaxy_platform:
                command += ["--linked-platform", galaxy_platform]
        elif provider == "americas":
            command = [sys.executable, str(COLLECTORS / "americas.py"), str(output)]
            if americas_config is not None:
                command += ["--config", str(americas_config)]
        else:
            command = [sys.executable, str(COLLECTORS / "windows_library.py"), provider, str(output)]
        try:
            if provider == "gog" and interactive:
                _collect_galaxy_interactive(output, galaxy_platform, epic_fallback=epic_manifest_unavailable)
                run = None
            else:
                run = subprocess.run(command, capture_output=True, timeout=90, check=False)
            if run is not None and run.returncode:
                if provider == "epic" and run.returncode in (10, 11, 12):
                    epic_manifest_unavailable = True
                    raise ValueError({
                        10: "Папка локальных манифестов Epic Games не найдена. Покупки аккаунта не проверялись.",
                        11: "Папка Epic Games найдена, но манифестов установленных игр (.item) нет. Покупки аккаунта не проверялись. Если Epic подключён к Galaxy, его записи можно получить через GOG.",
                        12: "Манифесты Epic Games есть, но завершённых игровых установок с названием и ID не найдено. Прежние данные не изменены.",
                    }[run.returncode])
                if provider == "americas":
                    raise ValueError({
                        3: "Файл config.json не найден. Для portable укажи текущий файл через --americas-config. Время неизвестно.",
                        4: "Лаунчер пока не записал счётчик. Время неизвестно; ноль не отправлен.",
                        5: "Не удалось прочитать счётчик из текущего config.json. Время неизвестно.",
                        6: "Лаунчер обновлял счётчик во время чтения. Повтори сбор.",
                    }.get(run.returncode, "Не удалось создать файл экспорта Americas Launcher."))
                error = run.stderr.lower()
                if provider == "hydra" and b"hydra_private_temp" in error:
                    raise ValueError("Для Hydra не удалось подтвердить приватную локальную папку Windows. Hydra пропущена; другие источники не затронуты.")
                if provider == "hydra" and b"both hydra database locations" in error:
                    raise ValueError("Найдены две базы Hydra. Запусти сборщик без --platform для выбора или явно укажи --hydra-db.")
                if provider == "gog" and any(tag in error for tag in (b"multiple", b"exactly one", b"select one", b"choice_required")):
                    raise ValueError("Найдено несколько библиотек GOG Galaxy. Запусти сборщик без --platform или укажи однозначную --galaxy-linked-platform.")
                if b"close" in error or b"unstable" in error:
                    raise ValueError("Закрой лаунчер и запусти сбор ещё раз.")
                raise ValueError("Не удалось прочитать источник. Проверь, установлен ли лаунчер и выбрана ли его библиотека.")
            with output.open(encoding="utf-8-sig") as file:
                payload = json.load(file)
            if payload.get("provider") != provider or not isinstance(payload.get("games"), list) or not payload["games"]:
                raise ValueError("Совместимых игр в источнике не найдено.")
            if output.stat().st_size > 300_000 or len(payload["games"]) > 2_000:
                raise ValueError("Экспорт превышает ограничение сайта: 300 КБ или 2000 игр.")
            results[provider] = len(payload["games"])
        except subprocess.TimeoutExpired:
            output.unlink(missing_ok=True)
            results[provider] = "Источник не ответил вовремя."
        except (OSError, ValueError, AttributeError) as error:
            output.unlink(missing_ok=True)
            results[provider] = str(error) if type(error) is ValueError else "Не удалось проверить результат экспорта."
    if epic_manifest_unavailable:
        _epic_fallback(folder, results, providers, galaxy_platform, interactive=interactive, opt_in=epic_galaxy_fallback)
    return folder, results


def main():
    if __package__:
        from .archive_bundle import EpicGalaxyFallback, collect_to_bundle
    else:  # Python entry point inside the downloaded Windows ZIP.
        from archive_bundle import EpicGalaxyFallback, collect_to_bundle

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", action="append", choices=PROVIDERS)
    parser.add_argument("--output-dir", type=Path, default=Path.home() / "Documents" / "Player Archive Exports")
    parser.add_argument("--hydra-db", type=Path)
    parser.add_argument("--galaxy-linked-platform", choices=["epic","steam","gog","uplay","xboxone"])
    parser.add_argument("--epic-galaxy-fallback", action="store_true",
                        help="Разрешить при отсутствии манифестов частичный кэш Epic из Galaxy; вместе с --galaxy-linked-platform.")
    parser.add_argument("--americas-config", type=Path, help="Путь к текущему локальному config.json Americas Launcher (в том числе portable).")
    args = parser.parse_args()
    if args.platform and args.epic_galaxy_fallback and not args.galaxy_linked_platform:
        parser.error("--epic-galaxy-fallback requires --galaxy-linked-platform.")
    selected = args.platform
    if not selected:
        print("Player Archive · Сбор игрового архива")
        print("1 — Hydra     2 — GOG Galaxy     3 — Xbox     4 — Epic Games     5 — Americas Launcher (GTA VI)")
        print("Закрой выбранные лаунчеры. Файлы останутся на компьютере.")
        try:
            tokens = input("Enter — собрать все; номера через пробел (например, 1 3); 0 или Q — выход: ").strip().lower().replace(","," ").split()
            if tokens in (["0"], ["q"], ["quit"], ["выход"]):
                return 0
            quick_all = not tokens
            numbers = {str(n): provider for n, provider in enumerate(PROVIDERS, 1)}
            selected = list(PROVIDERS) if quick_all or tokens in (["все"],["всё"],["all"]) else [numbers.get(t,t) for t in tokens]
        except (EOFError, KeyboardInterrupt):
            return 0
        if not selected:
            return 0
        if any(provider not in PROVIDERS for provider in selected):
            parser.error("Выбери номер от 1 до 5 или «все».")
        # A quick Enter uses only the conventional Americas path or an explicit CLI override.
        # It never scans for portable installs, and unknown data still never means zero.
        if not quick_all and "americas" in selected and args.americas_config is None:
            print(r"Americas Launcher: Enter для обычной установки. Для portable укажи файл LauncherData\AmericasLauncher\config.json из папки лаунчера.")
            try:
                entered = input("Путь к config.json или Enter: ").strip().strip('"')
            except EOFError:
                entered = ""
            except KeyboardInterrupt:
                return 0
            if entered:
                args.americas_config = Path(entered)
    try:
        bundle, results = collect_to_bundle(collect, selected, args.output_dir, hydra_db=args.hydra_db,
                                            galaxy_platform=args.galaxy_linked_platform, americas_config=args.americas_config,
                                            interactive=not args.platform, epic_galaxy_fallback=args.epic_galaxy_fallback)
    except KeyboardInterrupt:
        print("Сбор отменён. Файл для импорта не создан.", file=sys.stderr)
        return 130
    except OSError:
        print("Не удалось записать файл. Проверь свободное место и права на папку или укажи другую через --output-dir.", file=sys.stderr)
        return 2
    except ValueError:
        print("Собранные данные не прошли проверку. Файл для импорта не создан.", file=sys.stderr)
        return 2
    for provider, result in results.items():
        if isinstance(result, EpicGalaxyFallback):
            print(f"epic: игр через GOG Galaxy - {result.games} (частичный локальный кэш)")
        else:
            print(f"{provider}: игр в экспорте — {result}" if type(result) is int else f"{provider}: {result}")
    if bundle is not None:
        print("Один файл для импорта:", bundle)
        print("На сайте открой Настройки → Импорт с Windows и выбери этот JSON.")
    else:
        print("Ни один источник не удалось экспортировать. Файл для импорта не создан.")
    return 0 if all(type(result) is int or isinstance(result, EpicGalaxyFallback) for result in results.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
