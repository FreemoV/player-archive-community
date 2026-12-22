# Player Archive

[Русский](#русский) · [English](#english) · [Открыть сайт / Open the app](https://player-archive.player-archive-api.workers.dev/)

## Русский

**Библиотека и игровые часы в одном месте. Наконец видно, куда делся вечер.**

Player Archive сейчас в публичной бете. Здесь можно прочитать, что изменилось, сообщить о баге и предложить идею. В [обновлениях](CHANGELOG.md) проверяемые изменения отделены от уже доступных на сайте. Этот репозиторий не содержит код сайта или данные игроков. [Исходники Windows-сборщика, контрольная сумма и аудит](collector/README.md) открыты для проверки.

### Что уже работает

- **Единая библиотека.** Игры из разных источников, фильтры по источнику и жанру, известное игровое время и недавние события.
- **Steam.** После привязки можно синхронизировать библиотеку и накопленные часы. Список желаний и достижения отображаются, если Steam отдаёт эти сведения.
- **Профиль для ИИ.** Можно выгрузить полный профиль и самому решить, передавать ли его ассистенту. Сначала проверь, какие сведения в нём есть.
- **Импорт с Windows.** Один JSON для Hydra, GOG Galaxy, Xbox, Epic и поддерживаемых локальных счётчиков. Начиная с беты **#154** для Epic доступен запасной вариант: частичный кэш из выбранной тобой библиотеки GOG Galaxy, если подходящих манифестов установленных игр нет.

### Быстрый старт

1. Открой [Player Archive](https://player-archive.player-archive-api.workers.dev/) и войди через GitHub. Нужен Steam? Привяжи его в разделе **Источники** и запусти синхронизацию. Свой ключ Steam API вводить не нужно.
2. Если нужны данные с Windows, в разделе **Источники** скачай сборщик. Нужны Windows x64 и Python 3.10+; для Hydra также Node.js 18+ x64. Распакуй ZIP, закрой выбранные лаунчеры и запусти `Collect Player Archive.cmd`.
3. Проверь созданный `player-archive-*.json` и добавь его в **Настройки → Импорт с Windows**. Для обновления собери новый файл и импортируй его тем же способом.

### Что важно знать

- Доступность игр, часов и событий зависит от источника. Пропущенный счётчик означает «нет данных», а не ноль. Локальные манифесты Epic показывают установленные игры, а кэш Galaxy бывает неполным и не подтверждает покупки.
- Сборщик сохраняет файл на компьютере и ничего не отправляет сам. Импорт начинается, когда ты выбираешь файл на сайте и подтверждаешь его. Не публикуй архив, ключи или скриншоты с личными данными.

[Обновления](CHANGELOG.md) · [Планы](ROADMAP.md) · [Все Issues](../../issues) · [Сообщить о баге или предложить идею](../../issues/new/choose) · [Сообщить об уязвимости](SECURITY.md)

Хочешь поддержать проект? На [сайте](https://player-archive.player-archive-api.workers.dev/) внизу есть раздел **Поддержать автора**.

## English

**Your library and playtime in one place. See where the evening went.**

Player Archive is in public beta. Read the [release notes](CHANGELOG.md) to see which changes are live and which are still being checked. This repository is for feedback and ideas; it does not contain the website code or player data. [Windows collector source, checksum and audit](collector/README.md) are public for inspection.

### What works today

- **One library.** Browse games across sources, filter by source or genre, and see recorded playtime and recent activity.
- **Steam.** Connect your account to sync your library and recorded hours. Wishlist and achievement data appear where Steam provides them.
- **Profile export for AI.** Export your full profile and decide whether to share it with an assistant. Check what it contains before sharing.
- **Windows import.** One JSON file for Hydra, GOG Galaxy, Xbox, Epic, and supported local counters. Since beta **#154**, when no usable installed-game manifests are found, Epic can fall back to a partial cache from the GOG Galaxy library you select.

### Quick start

1. Open [Player Archive](https://player-archive.player-archive-api.workers.dev/) and sign in with GitHub. To add Steam, connect it under **Sources** and start a sync. You don't need your own Steam API key.
2. To import Windows data, download the collector under **Sources**. You'll need Windows x64 and Python 3.10+; Hydra also needs Node.js 18+ x64. Unzip it, close the launchers you plan to scan, and run `Collect Player Archive.cmd`.
3. Review the resulting `player-archive-*.json` and add it under **Settings → Import from Windows**. To refresh, create and import a new file the same way.

### Good to know

- Available games, hours, and activity vary by source. A missing counter means “unknown,” not zero. Epic's local manifests list installed games, while the Galaxy cache can be incomplete and doesn't verify purchases.
- The collector saves the file on your computer and does not upload it automatically. Import starts when you select and confirm it on the site. Don't post archive exports, keys, or screenshots with personal details.

[Release notes](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [All issues](../../issues) · [Report a bug or suggest an idea](../../issues/new/choose) · [Report a security issue](SECURITY.md)

Want to support the project? Look for **Support the author** in the footer of [the app](https://player-archive.player-archive-api.workers.dev/).
