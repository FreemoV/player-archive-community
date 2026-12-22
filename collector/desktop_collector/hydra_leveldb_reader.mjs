import { ClassicLevel } from "classic-level";
import { copyFile, mkdtemp, readdir, rm, stat } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { createWindowsHydraStage } from "./windows-private-hydra-temp.mjs";

const GAME_PREFIX = "!games!";
// Exclusive UTF-8 byte successor of the ASCII prefix: ! (0x21) → " (0x22).
const GAME_END = '!games"';
const LEVELDB_FILE = /^(CURRENT|LOCK|LOG(?:\.old)?|MANIFEST-\d+|OPTIONS-\d+|\d+\.(?:log|ldb|sst))$/i;

function signature(info) {
  return `${info.size}:${info.mtimeNs}:${info.ino}`;
}

async function listDatabaseFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    if (!entry.isFile() || entry.name === "LOCK" || !LEVELDB_FILE.test(entry.name)) continue;
    const fullPath = path.join(directory, entry.name);
    const info = await stat(fullPath, { bigint: true });
    files.push({ name: entry.name, signature: signature(info) });
  }
  files.sort((a, b) => a.name.localeCompare(b.name));
  if (!files.some((file) => file.name === "CURRENT") ||
      !files.some((file) => file.name.startsWith("MANIFEST-"))) {
    throw new Error("The selected directory does not look like a complete LevelDB database.");
  }
  return files;
}

async function createStableSnapshot(source, attempts = 3) {
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    const before = await listDatabaseFiles(source);
    const snapshot = process.platform === "win32" ? await createWindowsHydraStage() :
      await mkdtemp(path.join(os.tmpdir(), "player-archive-hydra-"));
    try {
      for (const file of before) {
        await copyFile(path.join(source, file.name), path.join(snapshot, file.name));
      }
      const after = await listDatabaseFiles(source);
      const stable = before.length === after.length &&
        before.every((file, index) =>
          file.name === after[index].name && file.signature === after[index].signature
        );
      if (stable) return snapshot;
    } catch (error) {
      await rm(snapshot, { recursive: true, force: true });
      throw error;
    }
    await rm(snapshot, { recursive: true, force: true });
  }
  throw new Error("Hydra database changed while being copied. Close Hydra completely and retry.");
}

export async function readHydraGames(databasePath) {
  const snapshot = await createStableSnapshot(databasePath);
  let db;
  try {
    db = new ClassicLevel(snapshot, {
      keyEncoding: "utf8",
      valueEncoding: "json",
      createIfMissing: false,
    });
    await db.open();
    const games = [];
    for await (const [key, value] of db.iterator({ gte: GAME_PREFIX, lt: GAME_END })) {
      if (typeof key !== "string" || !key.startsWith(GAME_PREFIX)) break;
      if (!value || typeof value !== "object" || Array.isArray(value)) {
        throw new Error(`Invalid JSON game record at ${key}`);
      }

      const identity = key.slice(GAME_PREFIX.length);
      const shop = value.shop;
      const objectId = value.objectId;
      if (typeof shop !== "string" || !shop.trim() ||
          !(typeof objectId === "string" || (typeof objectId === "number" && Number.isSafeInteger(objectId))) ||
          String(objectId).trim() === "" || `${shop}:${objectId}` !== identity) {
        throw new Error(`Hydra game key does not match its shop/objectId at ${key}`);
      }
      if (value.isDeleted === true) continue;
      if (typeof value.title !== "string" || !value.title.trim() || value.title.length > 300) {
        throw new Error(`Invalid Hydra game title at ${key}`);
      }

      const rawPlaytime = value.playTimeInMilliseconds;
      if (rawPlaytime !== null && rawPlaytime !== undefined &&
          (!Number.isFinite(rawPlaytime) || rawPlaytime > Number.MAX_SAFE_INTEGER || rawPlaytime < 0)) {
        throw new Error(`Invalid Hydra playtime at ${key}`);
      }

      games.push({
        external_id: identity,
        ...(typeof value.favorite === "boolean" ? { favorite: value.favorite } : {}),
        title: value.title.trim(),
        playtime_minutes: rawPlaytime == null ? null : Math.floor(rawPlaytime / 60000),
      });
    }

    return {
      provider: "hydra",
      captured_at: new Date().toISOString(),
      completeness: games.every((game) => game.playtime_minutes !== null) ? "complete" : "partial",
      games,
    };
  } finally {
    if (db) await db.close().catch(() => {});
    await rm(snapshot, { recursive: true, force: true });
  }
}

export async function resolveHydraDatabasePath(argument, appData = process.env.APPDATA) {
  if (argument) return path.resolve(argument);
  if (!appData) throw new Error("APPDATA is not set; pass the Hydra database path explicitly.");

  const candidates = [
    path.join(appData, "hydralauncher", "hydra-db"),
    path.join(appData, "hydralauncher-native", "hydra-db"),
  ];
  const valid = [];
  const invalid = [];

  for (const candidate of candidates) {
    try {
      const info = await stat(candidate);
      if (!info.isDirectory()) continue;
      await listDatabaseFiles(candidate);
      valid.push(candidate);
    } catch (error) {
      if (error?.code !== "ENOENT") invalid.push(error.message);
    }
  }

  if (valid.length === 1) return valid[0];
  if (valid.length > 1) {
    throw new Error("Both Hydra database locations exist. Pass --db with the database you want to read.");
  }
  if (invalid.length) {
    throw new Error(`No valid Hydra database was found in the default locations: ${invalid.join("; ")}. Pass --db to select a database explicitly.`);
  }
  throw new Error("No Hydra database was found in the default locations. Start Hydra once or pass --db with its database directory.");
}

async function main() {
  const args = process.argv.slice(2);
  const dbFlag = args.indexOf("--db");
  const outputFlag = args.indexOf("--output");
  if (dbFlag !== -1 && !args[dbFlag + 1]) throw new Error("--db requires a database directory.");
  if (outputFlag !== -1 && !args[outputFlag + 1]) throw new Error("--output requires a file path.");
  const knownFlags = new Set(["--db", "--output"]);
  for (let index = 0; index < args.length; index += 1) {
    if (knownFlags.has(args[index])) { index += 1; continue; }
    throw new Error(`Unknown argument: ${args[index]}`);
  }
  const databasePath = await resolveHydraDatabasePath(dbFlag === -1 ? undefined : args[dbFlag + 1]);
  const result = await readHydraGames(databasePath);
  const payload = { ...result, source_platform: "hydra", source_kind: "user_export" };
  const serialized = JSON.stringify(payload, null, 2) + "\n";
  if (outputFlag !== -1) {
    const { writeFile } = await import("node:fs/promises");
    const outputPath = path.resolve(args[outputFlag + 1]);
    await writeFile(outputPath, serialized, { encoding: "utf8", flag: "wx" });
    process.stdout.write(`Экспортировано игр: ${result.games.length}\nФайл: ${outputPath}\n`);
  } else {
    process.stdout.write(serialized);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main().catch((error) => {
    process.stderr.write(`Hydra reader: ${error.message}\n`);
    process.exitCode = 1;
  });
}
