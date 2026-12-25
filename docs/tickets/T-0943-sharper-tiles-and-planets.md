---
id: T-0943
title: Sharper tiles on the map and sharper planets in windows, made from our own graphics
status: open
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
