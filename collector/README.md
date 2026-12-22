# Player Archive · Windows collector #155

[По-русски](#по-русски) · [English](#english) · [Build instructions](BUILD.md) · [Audit scope](AUDIT.md)

## По-русски

**Проверяемые исходники Windows-сборщика беты #155, опубликованной 22.12.2026.** Снимок для проверки относится только к ZIP с хешем из [WINDOWS-ZIP.sha256](WINDOWS-ZIP.sha256). Для других версий сборщика контрольная сумма будет отличаться.

Сборщик читает выбранные локальные источники и сохраняет один JSON. В этой версии временная копия Hydra создаётся только в подтверждённой приватной папке локального профиля Windows. Если папку или права нельзя проверить, Hydra пропускается, остальные источники не меняются. При принудительном завершении приватная копия может остаться на компьютере.

Здесь нет серверного кода Player Archive, истории репозитория, данных игроков и поставляемых исполняемых файлов. Снимок доступен для проверки. Отдельная лицензия для авторского кода не заявлена; лицензии зависимостей лежат в `licenses/`.

**Проверка ZIP в PowerShell:**

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\player-archive-windows-x64.zip
~~~

Сравни результат с [WINDOWS-ZIP.sha256](WINDOWS-ZIP.sha256). Если [сайт](https://player-archive.player-archive-api.workers.dev/) ещё раздаёт прежнюю сборку или уже раздаёт другую, не применяй к ней этот хеш. Хеш подтверждает совпадение байтов, не доказывает безопасность сайта или сторонних компонентов. [Состав ZIP](windows-zip.manifest.json) · [Что проверено](AUDIT.md).

## English

**Source for the Windows collector beta #155, published 22 December 2026.** This snapshot is for the ZIP identified by [WINDOWS-ZIP.sha256](WINDOWS-ZIP.sha256). Other releases have different checksums.

The collector reads selected local sources and writes one JSON file. In this release, Hydra's temporary copy is made only in a verified private folder in the local Windows profile. If the folder or its permissions cannot be verified, Hydra is skipped and other sources are unaffected. Forcing the process to quit can leave a private copy on the computer.

This snapshot does not contain the website backend, repository history, player data, or executable binaries. The source is available for inspection; no separate license for the project's own code is declared here. Dependency licenses are in `licenses/`.

Run the PowerShell command above and compare the SHA-256 with [WINDOWS-ZIP.sha256](WINDOWS-ZIP.sha256). Do not apply this checksum to a different ZIP downloaded from [the app](https://player-archive.player-archive-api.workers.dev/). It confirms the bytes match, not that the service or third-party components have been proven safe. [ZIP inventory](windows-zip.manifest.json) · [Audit scope](AUDIT.md).
