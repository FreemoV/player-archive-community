import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { windowsKit } from "./desktop_collector/build-kit.mjs";

const manifest = JSON.parse(await readFile(new URL("./windows-zip.manifest.json", import.meta.url), "utf8"));
let archive;
await windowsKit().generateBundle.call({
  emitFile(asset) {
    assert.equal(archive, undefined, "Expected exactly one output");
    assert.equal(asset.type, "asset");
    assert.equal(asset.fileName, "downloads/player-archive-windows-x64.zip");
    archive = asset.source;
  },
});
assert.ok(archive instanceof Uint8Array, "No archive generated");
const sha256 = createHash("sha256").update(archive).digest("hex");
if (sha256 !== manifest.windows_zip_sha256) {
  throw new Error("The generated ZIP does not match the hardened collector candidate. Actual SHA-256: " + sha256);
}
const out = new URL("./dist/downloads/", import.meta.url);
await mkdir(out, { recursive: true });
const file = new URL("player-archive-windows-x64.zip", out);
await writeFile(file, archive);
console.log("Verified hardened collector candidate ZIP SHA-256: " + sha256);
