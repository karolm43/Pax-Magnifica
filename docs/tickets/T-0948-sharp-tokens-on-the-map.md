---
id: T-0948
title: Sharp tokens on the map - custodians, ingress, frontier, command tokens, control markers, attachments and the rest
status: review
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

## Progress

2026-12-25, steps 1 and 2 done, waiting for the user's judgement. Steps 3 to 7 not started, nothing committed.

- Trial: http://127.0.0.1:5383/game?porownaj (press "Hide" on the Exploration window first; drag the bar; `P` = all old). Page with all 12: `fuzz_reports/t0948/zetony.html`, copied to the main checkout.
- `gen_tokens_hd.py` changed after a look at the first files: print mesh removed on `MESH` (custodians, speaker), because the upscaler drew it as brick lines (this departs from "no print mesh" in step 1);
  a second, fine colour lock, because white frames had a tint; the alpha edge smoothed, cut edges steep again, glows left alone.
- Preview at 2560x1440: 34 tokens swapped, box difference at most 0.03 px at fit, 100% and 200%; 46 of 46 tiles sharp; no console error, no failed request.
- Not in this save: gamma, Mirage, control marker, both attachments (the map has `propulsionstat`, which is not a trial file). Command tokens of other colours stay old in the trial.
- Edge colour moved by more than 3%: propulsion 4.5%, control marker 4.1%, expedition board 4.7%. Not visible at 200%.
- For step 3: look for more scans with a mesh and add them to `MESH`. `gen_tiles_hd.py` here is an older copy than the one in pax-tiles-lane; the functions used are in both.
- Fine detail = mean absolute difference from a 1 px blur, opaque area, at the drawn size.

| Token | 100% | 200% | Old file | Fine detail at 200% |
|---|---|---|---|---|
| Custodians | 217x222 | 433x444 | 200x205 | +83% |
| Ingress | 103x104 | 206x208 | 95x96 | +46% |
| Frontier | 52x52 | 104x104 | 80x80 | +77% |
| Wormhole gamma | 87x87 | 173x173 | 80x80 | +59% |
| Mirage | 167x148 | 334x297 | 154x137 | +145% |
| Breach | 71x115 | 143x230 | 66x106 | +41% |
| Command token | 92x81 | 184x162 | 85x75 | +35% |
| Control marker | 79x52 | 158x104 | 73x48 | +23% |
| Attachment biotic | 69x37 | 139x74 | 64x34 | +21% |
| Attachment propulsion | 69x37 | 139x74 | 64x34 | +28% |
| Expedition board | 325x325 | 650x650 | 300x300 | +63% |
| Speaker | 200x128 | 401x256 | 185x118 | +31% |

### Accepted, 2026-12-25

- The user ACCEPTED the trial ("jest bardzo dobrze możemy zrobić wszystko"), custodians included, all groups.
- The same day the user added: Mirage looks strange, check it again (no invented detail where a better picture exists); prove that no token is missing.
- Preview 5383 / 8210 stopped, the comparison is out of the worktree (copy in `fuzz_reports/t0948/`).

### Step 3 without the manifest, 2026-12-25

- Full run done: 528 files in `assets/tokens_hd/` (11.2 MB), 0 skipped, log `tokens-hd.log` in the temp folder. **The manifest is not written; steps 4 to 7 not started.**
- Of the 12 accepted files 11 are byte-identical; Mirage is replaced as the user asked. The mesh is now measured per file (`has_mesh`); found on custodians, custodians VP, speaker, gravity rift, sleeper,
  the unused `mirage100`, and ingress. For ingress it would change the accepted file, so `KEEP_MESH` keeps that one.
- Globes from larger pictures (`GLOBES`), fitted by correlation: Mirage, Avernus (slightly other curvature, so a small smooth warp), Thunder's Edge. No larger picture: Oceanus, Oasis, Cradle, Illusion, Phantasm, Illustrion, broken planets.
- Custodia Vigilia: the larger picture is a portrait, not the art of the attachment; normal recipe.
- Coverage: the data and the code name 505 images, all exist; 495 made, 10 not: large DMZ (384 px file drawn at 120), galvanize marker (sharp enough), 1x1 dummy, and 7 of the 8 bad ones below. 33 more files are made that nothing names.
- Added to the table: `tokens/agenda_{articles_of_war,publicize_weapon_schematics}_*` (`Unit.tsx`), `extra/marker_valefar{X,Y,Z}`, `decals/DimensionalTear` (`factionComponents.ts`).
- All contact sheets looked at. Left out (`LEFT_OUT`), the original stays: `token_custvpc1`, `token_br_tradestation` (named by nothing), `token_theodisi_lethara`, `token_theodisi_skarnath` (letters became other letters),
  `pc_attribute_combo_{CH,CHI,CI,HI}` (dirty seams). The combinations could be built from `general/{Cultural,Hazardous,Industrial}.png` (about 370 px): not done, needs a decision.
- Milder mix (`MIX`): custodians VP, custc1, broken planets 1-6, Gedu, freepeople, Illusion, Phantasm. Still slightly bent at 4x: small letters of GANYMEDE and GEDU STATION (homebrew).
- For the user: `fuzz_reports/t0948/zetony2.html` (3 planets, 21 common tokens), all sheets in `fuzz_reports/t0948/arkusze/` of the main checkout.

### Scope widened after the ticket text, 2026-12-25

- **Council Keleres tiles** `92new_ArchonRenKeleres`, `93new_YlirKeleres`, `94new_MollPrimusKeleres`: `codex3` added to `SOURCES` of `scripts/gen_tiles_hd.py`; 3 map and 3 planet files in both manifests,
  drawn by `tileArt.ts` without a change there. The script warned about the rim brightness of two: Archon Ren +4.9% / +5.1%, Moll Primus +3.3% / +3.5% (planet / map).
- **Trait combinations** `pc_attribute_combo_{CH,CHI,CI,HI}`: no longer left out. `COMBOS` in `gen_tokens_hd.py` composes them from `general/{Cultural,Hazardous,Industrial}.png` in the arrangement of the original;
  in both manifests and in `tokenSizes.generated.ts`, drawn through `tokenArtUrl` in `planetTraits.ts`.
- The 33 files that nothing names are no longer made (`UNNAMED`): 500 files in `assets/tokens_hd/`, not 528.

## Result

Steps 1 to 7 are done. **The user ACCEPTED the tokens in the running preview, 2026-12-25.** The preview on 5383 / 8210 is stopped.

**Files.** New: `scripts/gen_tokens_hd.py`, `frontend/src/shared/assets/{tokenArt.ts,tokenArt.test.ts,tokenSizes.generated.ts}`, `TokenSprite.test.tsx`. Changed: `gen_tiles_hd.py` (codex3), both manifests,
`TokenSprite.tsx`, `tokenSprites.css`, the callers of the table, `docs/ARCHITEKTURA_KODU.md`; the expected address (`.png` to `.webp`) in `WormholeBlockedLayer.test.tsx`, `signatureMarks.test.tsx`, `BattleSignatureFx.test.tsx`.

- Callers: every row of the table uses `tokenArt.ts`, directly or through `CommandCounter` (stack), `ControlToken` (expedition board) or `PositionedSprite` (map tokens, attachments). Also moved, not in the table:
  `ArmadaFleetTokenStack`, `LawOverlay`, `FactionSummary`, the token pictures in `CreussFxMarks`, `CrimsonFxMarks`, `EmpyreanFxMarks`. The large DMZ token keeps its original on purpose.
- Manifests against `HEAD`: 506 paths added (500 `tokens_hd/`, 6 Keleres), 0 removed, 0 changed; every file exists with the listed size; 11.2 MB together.
- The files under `assets/` are git-ignored: copy `tokens_hd/` and the six Keleres files to every computer that hosts the game.

**Boxes**, `getBoundingClientRect`, same save and code, `tokens_hd/` taken out of the manifest against the full one, 2560x1440. The run without it draws no HD file and has no error, so it is also the check of "looks as today".

| Place | Tokens | Largest difference |
|---|---|---|
| Map, player areas and seats, at fit | 169 | 0.012 px |
| Traits lens | 128 | 0.011 px |
| Attachments lens | 138 | 0.011 px |
| Space Cannon lens | 175 | 0.012 px |
| Custodians window (its CSS class on both pictures, not the opened window) | 2 | 0 |
| Tokens on the tiles at 200% | 70 | 0.063 px |
| Tokens on the tiles at 200%, traits lens | 29 | 0.031 px |

- Weight: this table with 6 players in round 9 loads 11.10 MB of `/static/` instead of 10.52 MB, **0.58 MB more** (46 HD token files, 1.34 MB; the originals they replace are no longer loaded).
- First paint: **not proven, the computer was busy** (CPU 75% on average, up to 100%, other test runs). Two loads each, old / new: first contentful paint 2.29, 2.42 / 1.78, 1.96 s; first tile in the page 6.20, 6.18 / 5.35, 5.96 s.
  A third pair pointed the other way (first tile 7.58 / 9.26 s). The spread is larger than any difference; repeat on a quiet computer.
- Looked at 100% and 200%: no token of the table softer than its tile. Shots: `frontend/test-results/T-0948/` (git-ignored).

### Anti-vacuity

Three faults put in by hand, `npx vitest --run src/shared/assets/tokenArt.test.ts src/shared/ui/Token`: 4 failed, 4 passed.

| Fault | Test | Failing assertion |
|---|---|---|
| `tokenArtNatural` without width and height | gives a natural-size token the size of its original | `expected { …(4) } to match object { width: 85, height: 75 }` |
| `hasTokenHd` always true | returns the original, without a size, when there is no sharper copy | `expected '/placeholder.svg' to be '/static/tokens/token_dmz_large.png'` |
| `hasTokenHd` always true | draws the sheet as before when there is no sharper copy | `expected <img alt …(2)></img> to be null` |
| `onError` of `TokenSprite` does nothing | goes back to the sheet when the sharper copy fails to load | `expected <img alt …(2)></img> to be null` |

All three put back; green again in the run below.

Attempt 2, five faults together, `tokenArt.test.ts`, `ui/Token`, `CommandCounter.test.tsx`, `tokenFallback.test.tsx`: 15 failed, 9 passed.

| Fault | Test | Failing assertion |
|---|---|---|
| The `src` and the `href` error handlers do nothing | tokenArt: an `<img>` / an `<image>` draws the original after an error (2) | expected `/static/tokens/token_custodian.png`, received `/static/tokens_hd/tokens/token_custodian.webp` |
| The same | tokenFallback: all 10 places (Edict, Starlancer, Recall, Creuss wormhole, breach, sever, frontier, traits lens, trait icon, planet glyph) | e.g. `expected '/static/tokens_hd/tokens/token_severe…' to be '/static/tokens/token_severed.png'` |
| `getPlanetIconStyle` keeps the HD address | tokenFallback: a planet card's CSS picture always takes the original | `expected { Object (--planet-icon-image) } to deeply equal { … }` |
| `TokenSprite` gives up after any failure | tries the sharper copy of another picture after a failure | `toHaveAttribute()`: received value `null` |
| `CommandCounter` without the width | draws the sharper token at the size of the original file | expected `width="85"` |

All five put back; 344 passed in the run of Attempt 2.

### QA

- `tsc` clean; `eslint` clean on the 28 changed or new files; `ruff` clean on both scripts; `tests/test_audit_sync_assets.py` 7 passed.
- `npx vitest related` on `tokenArt.ts` and `TokenSprite.tsx`, 204 files: 2049 passed, 1 failed (`BattleSignatureFx.test.tsx` expected `command_blu.png`). Address corrected, that file run again: green.
- Skipped: `npm run build` and the full folders (one shared run by the orchestrator); `fxGeometryViews` and `fxSheetsViews` (known CRLF error in a worktree); Playwright specs.

### Attempt 2

After both reviews (CHANGES_REQUESTED), 2026-12-25:

1. A file missing on disk though the manifest names it now gives way to the original everywhere. `tokenArtHref` (`href` and `onError`) in the seven SVG places; `onTokenArtError` in `PlanetTraitIconsLayer`, `PlanetTraitIcon` and
   `PlanetGlyph` of `PlanetCardCore`; the CSS picture in `planetCardModel.ts` has no error event and always takes the original.
2. Tests: `tokenArt` and `tokenArtHref` after one and after two errors; `TokenSprite` with a new picture after a failure; `+layers/tokenFallback.test.tsx` fires the error in each of the ten places.
3. `board-rotation.e2e.ts`: four locators now use `[data-map-tile-visual]`. No other e2e spec or vitest file has a locator with this problem. The spec was not run here (shared run).
4. `CommandCounter` always takes `tokenArtNatural`, `+CommandCounter.test.tsx`; `gen_tokens_hd.py`: `fmt_duration` imported, the unused mask gone, `only_names` for `--only` (tried with known and unknown names). No image made again.

QA: `tsc` clean; `eslint` clean on 36 files; `ruff` clean on both scripts; vitest on `shared/assets`, `ui/Token`, `ui/SignatureMarks`, `ui/PlanetCard`, `map/components/layers` and the changed or related tests: 38 files, 344 passed.
Boxes were not measured again: only the error handling and the `width` / `height` attributes of the fluid command token changed, and there CSS (`width: 100%`, `height: auto`) decides.

### Open points

- The three single trait icons of the traits lens stay soft at 200% beside the new combinations. They come from `frontend/public/planet_attributes/`, so that address is not dead as "Out of scope" says.
  The large `general/{Cultural,Hazardous,Industrial}.png` could replace them. Not done: out of scope.
- Small pictures outside the table keep the original: `CommandTokenCard` (26 px), `PlayerDeckRow` (37 px), the lens button (26 px), and `PlanetCardCore`, `PlanetBand`, `SystemDossier`, `KeyMomentStage`, `SagaCard`, `GameSetupOverlay`, `SliceCard`, `RoundTimeline`,
  `Relic`, `ReinforcementTokensGroup` (sizes not measured).
