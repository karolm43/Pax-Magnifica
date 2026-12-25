---
id: T-0948
title: Sharp tokens on the map - custodians, ingress, frontier, command tokens, control markers, attachments and the rest
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

Everything that lies on the sharp tiles of T-0943 is as sharp as they are: the custodians token, ingress, frontier, wormholes, breach, token planets (Mirage, Thunder's Edge), faction tokens, command tokens,
control markers, attachments, the expedition board, the speaker plate. Size, place, clicks and effects stay as they are.

## Context

- User, 2026-12-25, on the preview of T-0943: "we have to upscale the tokens too, above all custodians and ingress, and probably everything that appears".
- Ships and ground units have their own ticket, T-0945. Leave them out.
- Upscaler and functions: `scripts/gen_tiles_hd.py` of T-0943 (`upscale`, `colour_lock`, `save_webp`); reuse by import. The program is in `C:\Users\Karol\AppData\Local\Temp\opencode\esrgan` and never enters the repository.
  It hung once for minutes with the GPU at 0%: keep the time limit per chunk.
- **The trap: many tokens are drawn at the natural size of the file.** A larger file without an explicit size makes the token larger. A few tokens are frames of a sheet, where a larger file does not fit at all.
- "HD file if the manifest has one, else the original": pattern `frontend/src/shared/assets/tileArt.ts` (T-0943). Most addresses go through `assetUrl()` (`frontend/src/shared/assets/resolveAsset.ts:70`).

Inventory of 2026-12-25 (sizes in px, "drawn" at 100% map zoom):

| Group | Files | Drawn by | Size comes from |
|---|---|---|---|
| Tokens, wormholes, token planets, anomalies | frames 48x48 to 200x205 of `assets/tokens/sheets/tokens-{official,homebrew}.webp`; the same art as single files `assets/tokens/token_*.png` (157) | `Token.tsx:67`, `:115`, `PositionedSprite.tsx:15`, `TokenSprite.tsx:25-31`, frames in `renderedSpriteDimensions.ts` | the frame; the fallback with a single file: natural |
| The same single files in windows | as above | `CustodiansClaim.tsx:89`, `:127`, `DimensionalTearToken.tsx:10`, popover icon `Token.tsx:211` | natural or CSS |
| Attachments | `assets/attachment_token/*.png` (144, mostly 64x34); frames in `assets/tokens/sheets/attachment-tokens-*.webp` | `AttachmentsLayer.tsx:24`, `:33` (70 px wide, larger than the file); `Token.tsx` | CSS; the frame |
| Command tokens | `assets/command_token/{command,fleet}_<colour>.png`, 85x75 | `CommandCounter.tsx:28`, `CommandCounterStack.tsx:35`, `SignatureMarks.tsx:238`, `:1848` | natural |
| Control markers | `assets/command_token/control_<colour>.png`, 73x48 | `ControlToken.tsx:21`, `:53`, `PdsControlToken.tsx:25`, `ExpeditionTokens.tsx:58` | natural; PDS: 80x80 in CSS, stretched today |
| Speaker, tyrant | `assets/tokens/token_{speaker,tyrant}.png`, 185x118 | frame on the map; `PlayerStatsArea.tsx:456`, `:462`, `Seats.tsx:84` | natural |
| Expedition board | `assets/general/Expeditions.png`, 300x300 | `ExpeditionLayer.tsx:26` | natural |
| Planetary shield | `assets/tokens/token_planetaryShield.png`, 128x125, drawn up to 243 | `PlanetaryShieldOverlayLayer.tsx:55` | natural and a transform |
| Trait combinations | `assets/planet_cards/pc_attribute_combo_*.png`, 46x38 to 46x47, drawn 80 wide | `planetTraits.ts:47`, `PlanetTraitIconsLayer.tsx:80` | CSS |
| Blocked wormholes | `assets/tokens/agenda_wormhole_blocked*.png`, 40x40 | `WormholeBlockedLayer.tsx:55` | natural |

Sharp enough already, leave them: faction emblems, border anomalies, production, damage and galvanize markers, tech icons, strategy cards, leaders, card backs.

## Steps

1. `+scripts/gen_tokens_hd.py` (`--exe`, `--only NAME...`, `--force`; existing results are skipped): 4x for the files of the table, colours and alpha edge locked to the original, no print mesh to remove, saved as
   `assets/tokens_hd/<folder>/<stem>.webp`. The soft edge must not get a light or dark rim. Print every file whose edge or mean colour moved by more than 3%.
2. **Trial first**: custodians, ingress, frontier, one wormhole, Mirage, one command token with a faction emblem on it, one control marker, two attachments, the expedition board. Then a page with the drag bar like
   `fuzz_reports/t0943/suwak.html` of T-0943 (old and new on the same sharp map). **Stop: the user judges it.** Address in `## Result`.
3. After the yes the whole run, at BelowNormal priority, then `uv run python -m src.audit --write-manifest`; the manifest diff may only add `tokens_hd/` paths.
4. One function beside `tileArt.ts`: address and original size of a token, HD if the manifest has it, else exactly what is drawn today. Where the size is natural today, `width` and `height` of the ORIGINAL are set, from the sizes the
   generator writes down (`+frontend/src/shared/assets/tokenSizes.generated.ts`), never from the loaded picture.
5. `TokenSprite`: with an HD file the token is drawn from it at the size of its frame; without one from the sheet as today. Class names, `data-` attributes and the element that effects and drag select stay.
6. The callers of the table. The PDS marker keeps its box of 80x80.
7. `docs/ARCHITEKTURA_KODU.md`: two sentences beside `tiles_hd`.

## Done when

- On the map at 100% and at the largest zoom no token of the table is softer than the tile under it; one look at a table with 6 players in a late round.
- Every token has the same box as before, compared by `getBoundingClientRect` on the same position with the old and the new files, on the map, in the player area, at the seats and in the custodians window.
- Without `tokens_hd/` in the manifest everything looks as today.
- The first paint of the map does not wait for the new files longer than for the old ones; `## Result` says how many MB more a full map loads.
- The user has accepted the trial and the running preview (at most 4 shots at 2560x1440).
- `### Anti-vacuity` for the size of a natural-size token and for the fallback.

## QA

```bash
uv run ruff check scripts/gen_tiles_hd.py
uv run pytest -q tests/test_audit_sync_assets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared src/domains/map src/domains/player src/domains/game-shell
npx vitest --run src/shared src/entities src/domains/map src/domains/player src/domains/game-shell
npm run build
```

## Out of scope

- Units (T-0945), tiles (T-0943), cards, portraits, emblems; new art or another look of a token.
- The dead address `/planet_attributes/` (`planetTraits.ts:36`); it goes to the backlog.
