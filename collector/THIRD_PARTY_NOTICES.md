# Third-party notices

This inventory describes third-party material involved in the collector, not a license grant for Player Archive's own code.

| Where | Dependency | Version | License |
| --- | --- | --- | --- |
| Hydra runtime in the ZIP | classic-level and its Windows x64 native addon | 3.0.0 | MIT |
| Native dependency bundled by classic-level | LevelDB | 1.20 | BSD 3-Clause |
| Bundled Hydra runtime | abstract-level | 3.1.1 | MIT |
| Bundled Hydra runtime | level-supports | 6.2.0 | MIT |
| Bundled Hydra runtime | level-transcoder | 1.0.1 | MIT |
| Bundled Hydra runtime | module-error | 1.0.2 | MIT |
| Bundled Hydra runtime | maybe-combine-errors | 1.0.0 | MIT |
| Build only | esbuild | 0.28.2 | MIT |
| Build only | fflate | 0.8.4 | MIT |

The seven runtime license files match the entries in the hardened candidate ZIP byte for byte. The build-only notices are from the installed dependencies used to reproduce that ZIP. See `licenses/`, the narrowed [package lock](package-lock.json), and the [ZIP inventory](windows-zip.manifest.json). Python, Node.js, and npm are supplied by the user, not distributed in this source snapshot.
