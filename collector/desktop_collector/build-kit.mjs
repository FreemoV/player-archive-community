// Build only explicitly listed program files. No user databases, settings or exports.
import { readFile, readdir } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { zipSync, strToU8 } from 'fflate';

const here = dirname(fileURLToPath(import.meta.url));
const root = dirname(here), modules = join(root, 'node_modules');
const filename = 'downloads/player-archive-windows-x64.zip';
export function windowsKit() {
  return { name:'player-archive-windows-kit', apply:'build', async generateBundle() {
    const files = {};
    for (const file of ['collect_all.py','windows_library.py','galaxy.py','americas.py','archive_bundle.py'])
      files['desktop_collector/'+file] = await readFile(join(here,file));
    // cmd.exe may misread LF-only batch labels. Canonicalize in the archive, independent of Git checkout settings.
    const cmd = await readFile(join(here,'Collect Player Archive.cmd'), 'utf8');
    files['Collect Player Archive.cmd'] = strToU8(cmd.replace(/^\uFEFF/, '').replace(/\r\n?|\n/g, '\r\n'));
    const output = await build({entryPoints:[join(here,'hydra_leveldb_reader.mjs')],platform:'node',format:'esm',target:'node18',
      absWorkingDir:root, bundle:true, write:false, metafile:true, legalComments:'inline',
      banner:{js:"import {createRequire as createKitRequire} from 'node:module'; const require=createKitRequire(import.meta.url);"},
      plugins:[{name:'windows-level-binding',setup(b) {
        b.onLoad({filter:/classic-level[\\/]binding\.js$/},()=>({contents:"module.exports=require('./classic-level.node');"}));
        b.onResolve({filter:/^\.\/classic-level\.node$/},()=>({path:'./classic-level.node',external:true}));
      }}]});
    files['desktop_collector/hydra_leveldb_reader.mjs']=output.outputFiles[0].contents;
    files['desktop_collector/classic-level.node']=await readFile(join(modules,'classic-level','prebuilds','win32-x64','classic-level.node'));
    const packages = new Set(Object.keys(output.metafile.inputs).map(f=>f.replaceAll('\\','/').match(/(?:^|\/)node_modules\/((?:@[^/]+\/)?[^/]+)/)?.[1]).filter(Boolean));
    for (const pkg of packages) {
      for (const f of await readdir(join(modules,pkg), {withFileTypes:true}))
        if (f.isFile() && /^(?:licen[sc]e|copying|notice)(?:$|[.-])/i.test(f.name))
          files['licenses/'+pkg+'/'+f.name] = await readFile(join(modules,pkg,f.name));
    }
    const leveldb = join(modules,'classic-level','deps','leveldb','leveldb-1.20');
    for (const name of ['LICENSE']) files['licenses/leveldb/'+name] = await readFile(join(leveldb,name));
    files['README.txt']=strToU8([
      'Player Archive — локальный импорт для Windows x64.',
      'Требуется Python 3.10+; для Hydra также Node.js 18+ x64.',
      'Распакуй папку, закрой выбранные лаунчеры и запусти Collect Player Archive.cmd. Enter на первом экране собирает все источники, 0 или Q — выход. Если найдено несколько баз Hydra или библиотек GOG Galaxy, выбери свою. Epic Games читает манифесты установленных игр, не список покупок. В разделе «Источники и настройки → Импорт с Windows» открой один созданный player-archive-*.json. Файлы не отправляются автоматически.',
      'Если Epic не найдёт установленных игр, выбери свою библиотеку GOG Galaxy для частичного кэша Epic или пропусти. Вход в Epic не требуется, отсутствующее время неизвестно.',
      'Для GTA VI выбери 5 (Americas Launcher). Enter — обычная установка; для portable укажи LauncherData\\AmericasLauncher\\config.json из папки лаунчера. В общий файл попадают только данные счётчика; исходный config.json сайту не нужен.',
      'Для Hydra сборщик временно копирует локальные файлы LevelDB в приватную папку профиля Windows. При аварийном завершении копия может остаться на компьютере; не прикладывай её к отчёту.',
      'Если источник недоступен, остальные сохранятся. Если данных нет ни у одного выбранного источника, пустой экспорт не создаётся.',
      ''
    ].join('\r\n'));
    this.emitFile({type:'asset',fileName:filename,source:zipSync(files,{level:6,mtime:new Date(2025,0,1)})});
  }};
}
