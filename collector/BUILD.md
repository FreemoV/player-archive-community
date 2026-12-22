# Build the Windows ZIP / Сборка ZIP для Windows

Runtime: Windows x64, Python 3.10+ and Node.js 18+ x64 for Hydra. The build was run on Windows x64 with Node.js 26.13.1 and npm 11.20.0. Building is separate from running the collector. The build does not inspect launcher data.

From an empty source checkout, install the pinned build dependencies from the public npm registry. This step requires network access. The collector does not install these packages or contact npm when you run it.

~~~powershell
npm.cmd ci --ignore-scripts --no-audit --no-fund --registry https://registry.npmjs.org/
node .\build-windows-zip.mjs
Get-FileHash -Algorithm SHA256 -LiteralPath .\dist\downloads\player-archive-windows-x64.zip
~~~

Use Windows x64 so the installed esbuild platform package and the packaged Hydra addon match the target. The build uses the Windows x64 `classic-level.node` already shipped inside the pinned `classic-level` npm package; it does not compile the addon from C++ source. No native binary or `node_modules` is included in this source snapshot. The build wrapper compares the ZIP with [this release digest](WINDOWS-ZIP.sha256) before saving it.

**Verification result:** the isolated build reproduced the published hardened ZIP byte for byte with the exact installed dependency versions used for the release. A fresh registry download was not independently verified. The original lock recorded package versions but no tarball integrity entries, so the narrowed lock does not invent them. Stop if your rebuilt ZIP does not match the expected digest; it isn't this release.

**Коротко:** сборка проверена на Windows x64 с закреплёнными локальными зависимостями. ZIP опубликованной версии совпал побайтно. Чистую загрузку из npm не проверили. Сетевой доступ нужен для установки зависимостей, но не для запуска самого сборщика.
