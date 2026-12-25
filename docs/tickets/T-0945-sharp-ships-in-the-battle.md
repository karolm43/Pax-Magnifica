---
id: T-0945
title: Sharp ships in the battle window, upscaled from our own sprites and without the white sticker outline
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

Ships and ground units in the battle window are sharp, also when T-0946 makes the big ones larger, and no longer look like stickers with a white rim.
Size, place, clicks and effects stay as they are.

## Context

- Spec: `docs/plans/battle-weapons-and-scale.md`, decision 4. The user agreed to the upscaler on 2026-12-25.
- Source: `assets/units/<colour>_<unit>.png`, 1x (`red_ff.png` 32x32, `red_dn.png` 77x76). `assets/units/x4/` is a plain resize without new detail and no code
  uses it: do not take it.
- Tried on 8 sprites on 2026-12-25: `realesrgan-x4plus`, 4x, PNG with alpha gives crisp plates and a clean black contour under the white rim. 8 sprites took 6.3 s
  with the start of the program, so about 720 files need roughly 10 minutes of GPU. Sample: `C:\Users\Karol\AppData\Local\Temp\opencode\sprite-look\cmp2.png` (upper row plain resize, lower row the model).
- Upscaler: the program of T-0943 (`C:\Users\Karol\AppData\Local\Temp\opencode\esrgan`, SHA-256 of the archive in that ticket). It never enters the repository.
  Reuse the functions of `scripts/gen_tiles_hd.py` (`upscale`, `colour_lock`, `save_webp`, made by T-0943) by import, do not copy them.
- The battle draws `<Unit scaleSprite>` in `frontend/src/domains/battle/BattleFleet.tsx:593` and `:617`. `frontend/src/shared/ui/Unit.tsx:65` takes the sprite from `getUnitSprite`
  (`frontend/src/shared/ui/Unit/unitSprites.ts:152`), a frame of a colour sheet. Many battle effects select `.unit-sprite`, so the element and its class must stay.
- Cheapest way in: a `UnitSprite` whose `image` is the HD file and whose frame is that whole file at the natural size of the old frame. Nothing else has to know.
- Whether a file exists is known from the asset manifest, as in `frontend/src/shared/assets/tileArt.ts` of T-0943.

## Steps

1. `+scripts/gen_units_hd.py` (arguments `--exe`, `--only NAME...`, `--force`; existing results are skipped). For every colour in `COLORED_SPRITE_COLORS` and the units `ff`, `dd`, `ca`, `cv`,
   `dn`, `fs`, `ws`, `mf`, `gf`:
   1. upscale 4x with `realesrgan-x4plus`, colours locked to the original;
   2. remove the white rim: from the transparent outside inwards through light pixels, stopping at the black contour, with a soft edge. The canvas keeps its size, so the
      hull does not move;
   3. save `assets/units_hd/<colour>_<unit>.webp`;
   4. print every sprite whose hull was eaten into (more than 3% of the area inside the black contour lost) or whose rim is still there. Look at the pale colours
      (`wtm`, `lgy`, `pld`) and the `split*` ones yourself.
2. Run it at a moment that does not disturb the user's game, then `uv run python -m src.audit --write-manifest`. The manifest diff may only add `units_hd/` paths.
3. `frontend/src/shared/ui/Unit/unitSprites.ts` and `frontend/src/shared/ui/Unit.tsx`: a way to ask for the HD sprite, off by default. No HD file (also relic units): the sprite of today.
4. `frontend/src/domains/battle/BattleFleet.tsx`: both places ask for it. A thin edge of light in the colour of the side (`--side-rgb`, already on `.shipSprite` in
   `frontend/src/domains/battle/BattleOverlay.module.css`) takes the place of the white rim. This is a plain version, T-0946 finishes the look.
5. `+frontend/src/shared/ui/Unit/unitSpritesHd.test.ts`: file present, file missing, relic unit, natural size unchanged.
6. `docs/ARCHITEKTURA_KODU.md`: two sentences beside `tiles_hd`.

## Done when

- In the battle a dreadnought drawn at twice its size is sharp, and no ship has a white rim; a black or dark blue ship still stands out from space.
- The ships stand exactly where they stood, the clickable area and the effects on the hull (flash, relic aura, galvanized, damage) work.
- Map, production, tables and player board show the sprites of today.
- Without `assets/units_hd/` in the manifest the battle looks as today.
- `## Result` names the size of the folder (expected below 30 MB) and the sprites the script printed.

## QA

```bash
uv run ruff check scripts/gen_units_hd.py
uv run pytest -q tests/test_audit_sync_assets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/Unit src/domains/battle
npx vitest --run src/shared src/domains/battle
npm run build
```

## Out of scope

- Ship sizes, weapons and flight (T-0946), sprites outside the battle window, other files in `assets/units/`.
- Hiding details of the sprites or repainting them.
