---
id: T-0943
title: Sharper tiles on the map and sharper planets in windows, made from our own graphics
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

System tiles on the map and the planets shown in the invasion, on the player board and in the faction intro are sharp instead of soft, and the
fine print mesh of the official tiles is gone. Colours, brightness, layout and clicks stay as they are. The user compared samples on 2026-12-25 and
chose the sharper model ("version A") for both the map and the planets, with one worry: planet names must not look machine-made.

## Context

- Tile files are about 345x299 px (`assets/tiles/`, spiral tiles about 416x386). A planet is cut from its tile by CSS: `frontend/src/entities/lookup/planetTileArt.ts:61`
  picks the file, `artStyle` (line 129) sizes the image in **pixels of the original tile**. A larger file with the same picture therefore needs no new
  outlines, centres or radii: only `src` changes, never `width`, `height`, `planetOutlines.json` or `planetArtRadius.json`.
- `frontend/src/domains/map/components/Tile.tsx:16` draws the map tile **at the natural size of the file**. A 2x file without an explicit size would double the tile.
- Map masks: `MapTile.module.css` `.tileSeamless` / `.tileSeamlessUncharted` (crop in percent, works at any resolution) and `frontend/src/entities/geometry/tileBackdropFilter.ts`
  (brightness per official tile keyed by `imagePath`, one LUT for Uncharted Space). Both stay unchanged and keep reading the **original** `imagePath` (`01_Jord.png`).
- `frontend/src/domains/setup/GameIntro.tsx:460` `MAX_ART_UPSCALE` caps the globe by `naturalWidth`; with the larger file the globe reaches its full size by itself.
- Tiles in play: `source` `base`, `pok`, `thunders_edge` and `uncharted_space` (PAX, d100-d123) in `assets/systems/*.json`: 252 images on 2026-12-25, 108 of them hyperlanes.
- `assets/tiles_hd/` is git-ignored like all graphics; `src/audit/assets_manifest.py` picks up a new folder by itself and `packaging/build_release.py` copies it. A tile that is not
  in the manifest falls back to the original.
- Upscaler: `realesrgan-ncnn-vulkan-20220424-windows.zip` from the release `v0.2.5.0` of `github.com/xinntao/Real-ESRGAN`, SHA-256
  `ABC02804E17982A3BE33675E4D471E91EA374E65B70167ABC09E31ACB412802D`. Already unpacked in `C:\Users\Karol\AppData\Local\Temp\opencode\esrgan` (user agreed to the download). It never enters the repository.
- Prototype scripts of the sample: `C:\Users\Karol\AppData\Local\Temp\opencode\hd-scripts\` (`descreen.py`, `mapsim.py`). The recipe below is complete without them.

What the sample showed (13 tiles):

| Finding | Consequence |
|---|---|
| Official tiles carry a periodic mesh; upscaled directly it becomes visible stripes | remove the mesh first |
| Uncharted Space tiles have no mesh; the mesh filter adds faint vertical lines (d115) | no mesh filter for `uncharted_space` |
| The upscaler lifts the dark rim of Uncharted Space tiles by 7-9%, some official ones by 4% | lock the colours to the original; after it every sampled tile was within 2% |
| Names in full "version A" have hard, slightly bent letters; a 50/50 mix with the cleaned original looks natural | the map uses the mix, the planet cut-outs the full version |

## Steps

1. `+scripts/gen_tiles_hd.py` (Pillow, NumPy, OpenCV through `uv run --with`, like `scripts/gen_planet_outlines.py`; arguments `--exe`, `--only NAME...`, `--force`). Existing results are skipped, so
   a broken run continues. For every tile in play:
   1. **Mesh**, not for `uncharted_space`: fill the transparent corners (OpenCV inpaint), pad by reflection (48 px), find peaks in the spectrum of the brightness of the central
      window (rows 13-87%, columns 26-74%, Hann window): frequency at least 0.27, at least 4.0 times the median of its ring (ring width 0.03), at most 60 peaks. Multiply the
      spectrum of each channel by Gaussian notches (sigma 0.011) at the peaks and their mirror images, with frequencies wrapping at 0.5. Alpha is untouched.
   2. **Upscale** 4x with the model `realesrgan-x4plus`, a whole folder per call.
   3. **Colour lock**: blur (sigma 6 px of the original, weighted by alpha above 250) the difference between the original and the result scaled down to its size, and add it to the result.
   4. **Save** WebP, quality 95, method 6: `assets/tiles_hd/planet/<stem>.webp` at 4x, full version, only for tiles with planets; `assets/tiles_hd/map/<stem>.webp` at 2x, the 50/50 mix of
      the full version and the cleaned original scaled up (for `uncharted_space`: the original scaled up), colours locked too.
   5. Print each tile whose rim brightness (metric of `scripts/gen_tile_brightness.py`) moved by more than 3%, or whose size is not exactly 4x / 2x of the original.
2. Run it for all tiles in the background. Measured on the user's RX 6750 XT: 25 to 38 s per tile, so 2 to 3 hours of GPU time. **Ask the user for the moment**: not while they play. Then
   `uv run python -m src.audit --write-manifest`; check that the manifest diff only adds `tiles_hd/` paths, and list anything else in `## Result`.
3. `+frontend/src/shared/assets/tileArt.ts`: one function that takes `imagePath` and `"map"` or `"planet"` and returns the HD address, or the original `/tiles/` address when the manifest has no HD file (never the
   placeholder in that case). `+frontend/src/shared/assets/tileArt.test.ts`: HD file present, HD file missing, unknown tile.
4. `frontend/src/domains/map/components/Tile.tsx`: the map file, with `width` and `height` from `tileOutline(systemId)`. `frontend/src/domains/map/components/layers/CreussFxMarks.tsx:67` `tileImage`: the same file, and check
   that its size does not come from the image.
5. `frontend/src/entities/lookup/planetTileArt.ts:67`: the planet file. Nothing else in this module changes.
6. Tests that name the old address: `frontend/src/domains/setup/introDossier.test.ts:190`, `frontend/src/domains/setup/GameIntro.test.tsx:136`, `frontend/src/domains/player/components/PlayerTab/board/BoardScene.test.tsx:53`.
   Add to `frontend/src/entities/lookup/planetTileArt.test.ts`: `width` and `height` stay those of the original tile, for a hex tile and for Creuss.
7. `docs/ARCHITEKTURA_KODU.md`: two or three sentences on `tiles_hd`, how to make it and the fallback.

## Done when

- On the map the official and the Uncharted Space tiles are sharper, lie exactly where they were, and no tile stands out as brighter or darker than before.
- Planets in the invasion, on the player board and in the intro are sharp; shaped ones (Lisis II, The Watchtower) keep their outline.
- With `assets/tiles_hd/` missing from the manifest everything looks as today.
- `## Result` names the size of `assets/tiles_hd/` (expected below 100 MB), every tile the script printed, and the tiles that still show a mesh.
- The user has accepted the look in a running preview, including planet names: at most 6 shots at 2560x1440 (map with official and PAX tiles, names close up, invasion, player board, intro).

## QA

```bash
uv run ruff check scripts/gen_tiles_hd.py
uv run pytest -q tests/test_audit_sync_assets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/assets src/entities/lookup src/domains/map/components
npx vitest --run src/shared/assets src/entities src/domains/map src/domains/setup src/domains/player src/domains/invasion
npm run build
```

## Out of scope

- The original files in `assets/tiles/`, the masks and filters of the map, `tileBrightness.generated.ts`, planet outlines and radii.
- Small tile thumbnails (`SeatBoard`, `SliceMiniMap`, `Tactical`), planets that are tokens and not tiles (Mirage, Thunder's Edge), cards, units and other graphics.
- Homebrew tiles outside the four sources above.
- Drawing the names as live text instead of the printed ones.

## Progress

Steps 1 and 2 only (steps 3-7 wait for T-0924 and T-0925).

- **Script**: `scripts/gen_tiles_hd.py` written (Pillow, NumPy, OpenCV; `--exe`, `--only NAME...`, `--force`).
  252 tiles in play; existing outputs skipped (resumable), each WebP written to a temporary name and
  renamed; upscaler called on a folder per chunk of 8 tiles; a line per tile with `eta` goes to the log.
  `ruff` clean; `mypy --ignore-missing-imports scripts/gen_tiles_hd.py` clean (plain `mypy` reports only
  the missing `cv2`/`PIL` stubs, the same as the existing scripts).
- **Trial** (`--only 01_Jord 41_GravityRift d115 51_Creuss`): 4 tiles in 2m03s cold (upscaler 22.1 s per
  tile, post 2.7-12.9 s), 43s warm on a second pass (upscaler 1.7 s per tile, GPU cache warm), i.e. about
  25-31 s per tile cold, matching the measured 25-38 s. All sizes exact: map 2x, planet 4x; alpha corners 0;
  RGB bias +0.4..0.6, MAE 2.5-4.0; native rim drift 0.4-2.6%. Mesh gone on the map and planets, names
  (`JORD`, `NAIRB`, `CREUSS`) read naturally on the map (the 50/50 mix). Trial images in
  `C:\Users\Karol\AppData\Local\Temp\opencode\tiles-trial\`.
  Script warning: `41_GravityRift: map rim brightness moved +4.7%` (the bookkeeping metric with the
  BOX downscale to 345x299; the raw upscaler already moves it +3.7% and every map variant tried stays at
  +4.5..4.9%, so it is an upscaler outlier, to be listed in `## Result`, not a script bug).
- **Full run** started 2026-12-25 13:51 local, detached, priority BelowNormal; 4 trial tiles already
  done, 248 tiles to make (248 map + 108 planet files). Log:
  `C:\Users\Karol\AppData\Local\Temp\opencode\tiles-hd.log` (`[k/248] <stem> ... eta=...`).
  Outcome below.

### 2026-12-25 15:05 — comparison sheets, hard stop for a hung upscaler, run state

- **Sheets** (worktree, `fuzz_reports/t0943/`, git-ignored): `mapa.png` (01_Jord, 112_Mecatol, 30_Mellon:
  left TERAZ = original scaled bicubically to 2x, right PO UPSCALE = `assets/tiles_hd/map/<stem>.webp`);
  `zblizenie.png` (01_Jord around Jord (170,128) and 30_Mellon around Mellon (137,88): 900x620 crop at 4x
  from `assets/tiles_hd/planet/`; Zohbat stays visible in `mapa.png`); `sasiedzi.png` (seven hexes,
  112_Mecatol in the middle, ring d106, 16_Arretze, d115, 74_Vega, d100, 68_Everra, once with the
  originals and once with the new map files, both through the game rim masks and tile brightness).
- **What I saw**:
  - `mapa.png`: TERAZ shows the print mesh plainly (grid over starfield, planets and labels); PO UPSCALE
    is clean, sharper, same layout, colours close (a little more local contrast in planets). Names and
    numbers intact: JORD with 4/2, MECATOL REX with 1/6, MELLON/ZOHBAT with 2/0 and 3/1; letter shapes
    kept, not bent or garbled. Planet continents, city lights, clouds and ring unchanged; no invented
    detail found.
  - `zblizenie.png`: both crops confirm the mesh gone and clean sharpening of continents/clouds/ice;
    `JORD` and `MELLON` and their numbers crisp and undamaged at 1:1.
  - `sasiedzi.png`: on both boards the starfields run continuously across the hex edges; no bright or
    dark seam line, no tile standing out. At 1:1 checked Mecatol-Troag (top), Mecatol-Arretze (right),
    Mecatol-Vega Minor (bottom) and Everra (left): edges match, no gaps. Only remark: in the bright
    Everra nebula the sharpened halftone looks slightly painterly at extreme zoom; nothing in the rims.
  - Bad side: the upscaler moves rim brightness on many tiles (49 + 9 warning lines in the two logs),
    worst the thunders_edge fractures (`fracture1/4/6/7`: map +5.5..+11.1%, planet +6.9..+7.7%) and
    `d111` +3.1%; in the seven-hex board no seam became visible from it. Full list goes to `## Result`.
- **Script**: `CHUNK_TIMEOUT = 600` s per upscaler call; a timeout kills the call (`subprocess.run`
  timeout), clears partial files and retries once; two timeouts skip the chunk with
  `! SKIPPED chunk after two timeouts: <stems>`, the run continues, the summary counts skipped tiles and
  the exit code is 1 when anything was skipped (`! SKIPPED tiles ...`). `ruff` clean,
  `mypy --ignore-missing-imports` clean (plain mypy only the missing `cv2`/`PIL` stubs). Retry/skip logic
  checked with a stubbed `subprocess.run` (one timeout -> second call succeeds; two -> False, outputs
  cleared). The running process kept the old code.
- **Run state**: the restarted run (started ~15:00 with 228 done, 24 left) did not hang on d107-d114 and
  finished at 15:02:53 (`done: 24 tiles in 3m50s, 9 warnings`). Complete set: 252 map + 111 planet WebP
  files, 43.1 MB, no `.tmp` leftovers; logs `tiles-hd-1.log` (first run, up to d106) and `tiles-hd.log`
  (second run, d107 to the end). No process is left running. Next: `uv run python -m src.audit
  --write-manifest`, check only `tiles_hd/` paths are added, then steps 3-7.

### 2026-12-25 - temporary live comparison on the preview

- For the user's inspection in the running preview 5363: `frontend/public/compare-tiles.js` (untracked) and
  one conditional script block in `frontend/index.html` that loads it when the address has `?porownaj`
  (open `http://127.0.0.1:5363/game?porownaj`). Neither is part of the deliverable.
- `fuzz_reports/t0943/suwak.html` + its WebP shots stay in the worktree (ignored) for T-0948; also copied
  to `C:\Users\Karol\Desktop\Pax Magnifica\fuzz_reports\t0943\`.
- Live bar checked headless at 2560x1440: Fit, 100% and max 200%: 46/46 copies of `/tiles/<stem>.png` right
  after every `/tiles_hd/map/<stem>.webp` tile, box delta 0 px, cut at the bar delta 0 px, 0 errors;
  handle drag to x=900, `P` (whole old `inset(0px)` / back to split), ctrl+wheel zoom and map drag still work.
- Drawn tile: Fit 122.01x105.74 px; 100% 384.96x333.62 px; max 200% 769.92x667.25 px (DPR 1) against
  old 345x299 and new 690x598. Over 345 px drawn (above ~90% zoom) the old file is enlarged and the new
  still has spare pixels. Laplacian variance on planet discs (old = mesh-notched original 345 px, new =
  map 690 px, both LANCZOS to the drawn size, 34 planet tiles): 100% old 8689.5/new 8499.2 (0.98x, median
  per tile 0.93x); max 200% old 1390.6/new 2107.5 (1.52x, median 1.50x); crossover around 120% (1.11x).

## Result

**Images**: I can view images; the sheets, shots and the live page were looked at and also measured
in pixels/spectra (each number says which).

**Changed files**: `+scripts/gen_tiles_hd.py`, `scripts/gen_tile_brightness.py`;
`+frontend/src/shared/assets/tileArt.ts`, `+tileArt.test.ts`, `resolveAsset.ts`, `resolveAsset.test.ts`;
`frontend/src/domains/map/components/Tile.tsx`, `+Tile.test.tsx`,
`frontend/src/domains/map/components/layers/CreussFxMarks.tsx`, `CreussFxMarks.test.tsx`;
`frontend/src/entities/lookup/planetTileArt.ts`, `planetTileArt.test.ts`;
`frontend/src/domains/setup/introDossier.test.ts`, `GameIntro.test.tsx`;
`frontend/src/domains/player/components/PlayerTab/board/BoardScene.test.tsx`;
`frontend/src/domains/player/components/PlanetCard/PlanetCard.tsx`;
`frontend/src/shared/ui/PlanetGlobe/PlanetGlobe.tsx`, `PlanetGlobe.test.tsx`;
`audit/assets_manifest.json`; `frontend/src/shared/assets/assetManifest.json`;
`docs/ARCHITEKTURA_KODU.md`; this ticket. Ignored/untracked assets: `assets/tiles_hd/`,
`fuzz_reports/t0943/` (sheets, `suwak.html` + 6 WebP views, `compare-tiles.js` kept for T-0948),
`frontend/test-results/T-0943/` (5 shots), `saves/t0867/`. The temporary preview files
(`frontend/public/compare-tiles.js`, the `?porownaj` block in `frontend/index.html`,
`scripts/ui_refactor_dev.mjs`) were removed; the preview 5363 / 8190 is stopped.

**Size**: `assets/tiles_hd/` 363 WebP files (252 map 2x + 111 planet 4x), 45,166,842 bytes = 43.1 MiB
(45.2 MB), below 100 MB.

**Whole map load**: the 46 map tiles in the preview loaded 3.78 MB (3,963,160 response bytes) against
7.98 MB of the same original PNGs: the browser loads **4.20 MB less** (−53%), not more.

**Tiles the script printed** (41 tiles in the two logs, 58 lines, plus `41_GravityRift` from the trial;
none had a wrong size):
```text
41_GravityRift map +4.7%
02_MollPrimus planet +3.3% map +3.7%; 03_Darien planet +4.4% map +4.4%;
06_000 planet +4.0% map +4.3%; 109_Bellatrix map +4.1%; 110_Horizon planet -5.1%;
115_Industrex planet +3.4% map +3.4%; 116_Lemox map +3.9%; 13_Trenlak map +4.0%;
14_ArchonRen planet +4.8% map +5.0%; 15_Retillion planet +3.0% map +3.5%;
19_Wellon map +3.0%; 20_VefutII planet +4.3% map +4.2%; 21_Thibah map +3.4%;
22_Tarmann planet +4.5% map +4.5%; 24_MeharXull planet +3.8% map +4.7%;
25_Quann planet +3.5% map +4.1%; 28_Tequran planet +4.8% map +5.1%;
29_Qucenn map +3.7%; 30_Mellon planet +4.7% map +5.2%; 33_Corneeq map +3.9%;
35_Bereg planet +4.6% map +4.8%; 38_Abyz map +3.3%; 39_AlphaWH map +5.2%;
44_Asteroids map +4.1%; 45_Asteroids map +4.5%; 46_Void map +3.0%;
47_Void map +3.3%; 48_Void map +4.2%; 53_Arcturus planet +3.1%;
59_ArchonVail planet +3.5% map +3.5%; 71_Bakal map +3.0%; 72_Lisis map +3.5%;
79_AsteroidsAlphaWH map +3.1%; 80_Supernova map +3.1%; 94_SorrowWH map +3.1%;
d111 map +3.1%; fracture1 planet +8.9% map +5.5%; fracture2 map +6.5%;
fracture4 planet +7.7% map +5.9%; fracture6 map +11.1%; fracture7 planet +6.9% map +5.6%
```

**Rest of the mesh — known limit, accepted by the user.** The user saw the running game, accepted it
("definitely better than before"), and the faint lines may stay; no second GPU run. Measured for the
five tiles named in `3-fracture-close-up.png` (`64_Atlas`, `50_Void`, `40_BetaWH`, `110_Horizon`,
`03_Darien`): originals 8-26 Step-1 peaks, prominence 4.0-43.0; after the notch filter 0.0-4.2
(median 0.1-0.4); HD 2x map files at the old frequencies 0.1-3.9 (median 0.6-1.2, none ≥4); HD
downscaled to 345 / 289 px max 3.4-3.9 (none ≥4). A 135x100 crop of `64_Atlas` from the 75% screenshot
shows the faint grid, spectral peaks up to 3.9 at the scaled frequencies. So a faint rest below the
ticket's 4× threshold remains; only these five tiles were measured — the full 252-file scan was not
run before the user accepted.

**Manifest diff**: `--write-manifest` on this worktree also picked up unrelated assets (not this
ticket): 7 added files (`extra/battle_background.jpg`, `extra/battle_ground.jpg`,
`extra/invasion_bombard.jpg`, `extra/lobby.jpeg`, `extra/production_bg_old.jpg`, `extra/tech1.jpeg`,
the `server_icons/proto_asyncti_icon_ragnad…png` name variant) and changed `extra/strategy2.jpg`
(3,150,749 -> 2,582,107 bytes, new sha256). They were left out; both manifests were written as HEAD +
only the `tiles_hd/` entries. Final diff: **only 363 `tiles_hd/` paths added** (252 map, 111 planet),
0 removed, 0 changed. With no HD entry in the manifest `tileArtUrl` returns the original `/tiles/`
address (tested with `00_blank.png`, never the placeholder; unknown tile -> resolver placeholder).

**Drawn size and fine detail per zoom** (2560x1440, DPR 1; old file 345x299, new 690x598):

| view | drawn tile px | old scale | new scale | Laplacian var old -> new (planet discs, mesh left out) |
|---|---|---|---|---|
| Fit | 122.01x105.74 | x0.354 | x0.177 | 15602.5 -> 14664.1 (0.94x) |
| 60% | 230.98 | x0.669 | x0.335 | 13397.1 -> 12335.3 (0.92x) |
| 75% | 288.72 | x0.837 | x0.418 | 11828.7 -> 10978.2 (0.93x) |
| 90% | 346.47 | x1.004 | x0.502 | 9659.9 -> 9345.3 (0.97x) |
| 100% | 384.96x333.62 | x1.116 | x0.558 | 8689.5 -> 8499.2 (0.98x; median per tile 0.93x) |
| 120% | 461.95 | x1.339 | x0.669 | 5858.3 -> 6526.1 (1.11x) |
| 150% | 538.95 | x1.562 | x0.781 | 3979.2 -> 4884.8 (1.23x) |
| 180% | 692.93 | x2.008 | x1.004 | 1933.2 -> 2807.6 (1.45x) |
| 200% (max) | 769.92x667.25 | x2.232 | x1.116 | 1390.6 -> 2107.5 (1.52x; median per tile 1.50x) |

The old file stops having real pixels above 345 px drawn (~90% zoom); the new is enlarged only above
690 px (~180%). In Laplacian variance on the planets (old = mesh-notched 345 px original, new = 690 px
map, both LANCZOS to the drawn size, planet discs radius x0.78, 34 tiles) the new is equal at 100%
(0.98x) and clearly ahead from 120% (1.11x) to the max 200% (1.52x).

**Preview / shots / comparison page**:
- Preview was on `http://127.0.0.1:5363/game?porownaj`, backend 8190, copy
  `saves/t0867/t0929-5363.db` of T-0929's save (pointer 89: Crimson Rebellion, round 1 invasion
  Corneeq/Resculon, Fracture in play, official base/PoK/Thunder's Edge tiles; no PAX-d tiles on this
  map). Stopped now. Checks in the running preview: 46 map tiles, all requests
  `/static/tiles_hd/map/*.webp` (200), `currentSrc` HD, natural 690x598, attrs 345x299 (44 hex) and
  416x386 (2 spiral); layout with originals routed into the same URLs differs by 0 px (no tile
  doubled, moved or missing).
- Live bar for the user (`?porownaj`, removed now): 46/46 old copies right after every HD map image,
  under overlays, box delta 0 px, cut delta 0 px at Fit, 100% and max 200%, handle drag x=900, `P`
  whole-old toggle, ctrl+wheel zoom and map drag still work, 0 console errors. `compare-tiles.js` is
  saved at `fuzz_reports/t0943/compare-tiles.js` for T-0948.
- Shots in `frontend/test-results/T-0943/` (2560x1440): `1-whole-map.png`, `2-names-close-up.png`,
  `3-fracture-close-up.png`, `4-invasion.png`, `5-player-board.png`; no `6-intro.png` (new-game lobby
  preview was flaky and the user accepted the running game first; intro HD src is covered by tests).
  `fuzz_reports/t0943/suwak.html` + 6 WebP shots (`map/mecatol/fracture-{old,new}.webp`) are in the
  worktree and copied to `C:\Users\Karol\Desktop\Pax Magnifica\fuzz_reports\t0943\`; the six shots were
  made from 5363 with the interface hidden, 46/46 sources swapped to `/tiles/*.png`, 0 decode failures,
  layout delta 0 px.

**QA** (ticket QA without `npm run build`; vitest with `--maxWorkers=3`):
- `uv run ruff check scripts/gen_tiles_hd.py` -> No issues found
- `uv run pytest -q tests/test_audit_sync_assets.py` -> 7 passed
- `npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found (exit 0)
- `npx eslint src/shared/assets src/entities/lookup src/domains/map/components` -> No issues found
- `npx vitest --run --maxWorkers=3 src/shared/assets src/entities src/domains/map src/domains/setup
  src/domains/player src/domains/invasion` -> 131 files, 1080 tests passed
- `uv run pytest -q tests/test_tickets.py` -> 6 passed
- `mypy --ignore-missing-imports scripts/gen_tiles_hd.py` clean; plain mypy only reports missing
  `cv2`/`PIL` stubs like the existing scripts. Skipped: `npm run build` (per brief), Playwright/e2e
  (not in QA), frame times (deferred to a quiet machine; earlier numbers were taken with full pytest
  at 100% CPU and discarded).

### Anti-vacuity

- `tileArt.ts`: made `tileArtUrl` return the original URL for HD hits; `npx vitest --run
  src/shared/assets/tileArt.test.ts` failed at `tileArt.test.ts:7:46` (expected
  `/static/tiles_hd/map/01_Jord.webp`, got `/static/tiles/01_Jord.png`); restored -> 3 passed.
- `planetTileArt.ts`: set `src` to `/static/tiles/${tile.imagePath}`; `npx vitest --run
  src/entities/lookup/planetTileArt.test.ts src/domains/setup/introDossier.test.ts
  src/domains/setup/GameIntro.test.tsx src/domains/player/components/PlayerTab/board/BoardScene.test.tsx`
  failed at `planetTileArt.test.ts:41` (`16_Arretze`), `introDossier.test.ts:190` (`51_Creuss`),
  `GameIntro.test.tsx:136` (`51_Creuss`), expected `/static/tiles_hd/planet/...`, got
  `/static/tiles/...`; restored -> 5 files, 68 tests passed.
Open questions: none. Frame times follow later.

### Attempt 2 — review rework: manifest path restored, HD fallback, `hasAsset`, tests and cleanup

- **Manifests**: rebuilt both from `git show main:<file>` in UTF-8 with LF plus the 363 `tiles_hd/`
  entries; `server_icons/proto_asyncti_icon_ragnadök.png` and every main path are byte-identical.
  Diff vs `main`: **only 363 `tiles_hd/` paths added** (252 map, 111 planet), 0 removed, 0 changed
  in `audit/assets_manifest.json` and `frontend/src/shared/assets/assetManifest.json`.
- **Fallback**: added `hasAsset` to `resolveAsset.ts`; `tileArt.ts` no longer reads
  `assetManifest.json` and exports `tileArtFallbackUrl`/`fallbackTileArt`
  (`/static/tiles_hd/(map|planet)/<stem>.webp` -> `/static/tiles/<stem>.png`, null otherwise),
  wired in `Tile.tsx`, `CreussFxMarks.tsx` `<image>` `href`, `PlanetGlobe.tsx` `PlanetCutout` and
  `PlanetCard.tsx`; no loop when the original also fails. `Tile.tsx` spreads `imgProps` before
  `src`/`width`/`height`.
- **Tests**: new `Tile.test.tsx` (HD address and 345x299 hex / 416x386 spiral + once-only fallback);
  `CreussFxMarks.test.tsx` (HD hrefs/sizes + fallback); `PlanetGlobe.test.tsx` (fallback then owner
  `onError`); `resolveAsset.test.ts` (`hasAsset`); `tileArt.test.ts` (fallback helper);
  `planetTileArt.test.ts` moved its two `src` assertions into the existing tests;
  `BoardScene.test.tsx` filters only `/tiles_hd/planet/`; `GameIntro.test.tsx` fires twice to drop
  a planet after the fallback.
- **Scripts**: `gen_tile_brightness.py` exports one `metric` (Path or Image) and guards `main()`;
  its generated `tileBrightness.generated.ts` is byte-identical before/after (sha256 equal).
  `gen_tiles_hd.py` imports that metric, drops the `scale()` wrapper and the never-firing size
  warning, skips/names a failing tile and exits 1 while continuing; `upscale`, `colour_lock` and
  `save_webp` signatures kept. Proof without a new GPU run: `01_Jord` and `51_Creuss` written to a
  temp folder match `assets/tiles_hd` map and planet files byte-for-byte (sha256 equal); a run with
  only `01_Jord.png` present processed `01_Jord`, skipped `51_Creuss` by name and exited 1.
- **QA (Attempt 2)**: `uv run ruff check scripts/gen_tiles_hd.py scripts/gen_tile_brightness.py` ->
  clean; `uv run mypy --ignore-missing-imports scripts/gen_tiles_hd.py` -> clean;
  `uv run pytest -q tests/test_audit_sync_assets.py` -> 7 passed;
  `uv run pytest -q tests/test_tickets.py` -> 6 passed;
  `npx tsc --noEmit -p tsconfig.app.json` -> no errors;
  `npx eslint` on the changed frontend files -> no issues;
  `npx vitest --run --maxWorkers=2` on `src/shared/assets`, `src/entities`,
  `Tile.test.tsx`, `CreussFxMarks.test.tsx`, `BoardScene.test.tsx`, `src/domains/player/components/PlanetCard`,
  `src/shared/ui/PlanetGlobe`, `introDossier.test.ts`, `GameIntro.test.tsx` -> 38 files, 281 tests
  passed. Images: no new shots or GPU run in the rework (numbers/hashes measured). Skipped per brief:
  `npm run build`, Playwright/e2e, frame times (deferred).

**Anti-vacuity (Attempt 2)**:
- `fallbackTileArt` body temporarily reduced to `return false`: `tileArt.test.ts:44:45` (expected
  `true`, got `false`), `Tile.test.tsx:27:17`, `PlanetGlobe.test.tsx:40:17`,
  `CreussFxMarks.test.tsx:47:40` failed (expected `/static/tiles/...`, got HD address); restored ->
  38 files, 281 tests passed.
- `tileArtUrl` HD lookup temporarily bypassed (always original): `tileArt.test.ts:7:46`,
  `Tile.test.tsx:9:17`, `Tile.test.tsx:17:17`, `Tile.test.tsx:28:25`,
  `CreussFxMarks.test.tsx:47:40` and both `BoardScene.test.tsx` tile tests failed (expected HD
  address/size, got original); restored -> 38 files, 281 tests passed.

### Attempt 3

The swap on error is shared now: `fallbackAsset` beside `hasAsset` in `resolveAsset.ts`, the mapper of tiles stays in `tileArt.ts` (last point of the ponytail review). The model of the builder ran out of its limit
after the code; the checks of this attempt are those of the shared final run (see `docs/PROGRESS.md`).
