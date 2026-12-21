---
id: T-0860
title: Faction emblem above the VP count in the player deck row is visually centred
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The round faction emblem above the big VP number in the player panel seat column looks centred in that column for
every faction.

## Context

- User report 2026-12-21 with screenshot (Saar): "niewycentrowane ikony frakcji"; user clarified: the emblem above "0".
- `frontend/src/domains/player/components/deck/PlayerDeckRow.tsx:120-122` plain `<img className={styles.sig}>`;
  `PlayerDeck.module.css:156-176` `.seat` grid `justify-items: center`, `:261-266` `.sig` 32x32 `object-fit: contain`.
  The box is centred, so the glyph is off-centre inside the source image (`getFactionImage`,
  `usePlayerCardComputedData.ts:13-17`). Elsewhere the game uses `CircularFactionIcon` - reuse the same component if it
  solves it ("same game object = same component", AGENTS.md).
- Watermark `.seat::before` (`:178-190`) is fine.
- Check several factions (official + PAX + DS) - the fix must not be per-faction CSS.

## Steps

1. Baseline shots of the seat column for ~6 factions.
2. Make the emblem visually centred (designer's choice of approach).
3. Update tests if markup changes.
4. After shots in `## Result`.

## Done when

- Emblem centred for all checked factions; tsc, eslint, vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player/components/deck
npx vitest --run src/domains/player/components/deck
```

## Out of scope

- Faction image assets, the rest of the player row.

## Progress

- Done: root cause, fix, test, before/after shots, QA. Next: review.

## Result

**Root cause (not the images):** all 34 enabled faction PNGs have their glyph centred (alpha bbox centre within 0.8 %).
The nowrap `N VP to win` readout (`PlayerDeck.module.css` `.vp small`, ~99 px) was wider than the 88 px spine. The
spine had no `grid-template-columns`, so its implicit track grew to 99 px and `justify-items: center` centred the
emblem and VP numeral in that track. Every faction shifted the same ~5.6 px right, and the readout was clipped
("10 VP to wi"). `CircularFactionIcon` renders the same `/factions/<id>.png`, so swapping to it would not change
anything. The `<img>` stays.

**Fix (CSS only, no markup change):** `frontend/src/domains/player/components/deck/PlayerDeck.module.css`
- `.seat`: `grid-template-columns: minmax(0, 1fr)` pins the track to the spine width; `padding-left: 3px` centres
  the content in the gauge well, right of the 3 px colour bar.
- `.vp small`: `white-space: nowrap` replaced by `max-width: 100%; text-align: center; text-wrap: balance`. It now
  reads "10 VP / to win" on two lines inside the spine.

Measured centre of emblem and numeral, relative to the seat's left edge (same for all six seats and the swapped
images):
- 1920x1080 (88 px seat): before 49.6, after 45.5, which is the middle of the 3–88 well.
- 1366x768 (74.8 px seat): before 42.2, after 38.7.

**Factions checked:** official saar, empyrean (PoK), mentak, keleresa (Codex), deepwrought and ralnel (Thunder's
Edge). Only official sources are enabled, so PAX/DS factions cannot be seated. Their images (arvaxi, kairn,
ponthous) were swapped into seats 1–3 through the DOM for the `*-ds.png` shots. Those three PNGs carry their own
glyph offset of up to 5–7 % (about 2 px at 32 px). That is asset-level and out of scope.

**Test:** `frontend/src/domains/player/components/deck/PlayerDeck.test.ts` (new) guards the two CSS rules. jsdom has
no layout; same pattern as `styles/zIndexVariables.test.ts`.

### Anti-vacuity

With the HEAD `PlayerDeck.module.css` restored, both tests fail (`2 failed`). With the fix, both pass.

**QA (frontend/):** `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/domains/player/components/deck`
exit 0; `npx vitest --run src/domains/player/components/deck` 2/2 passed.
Skipped: backend QA (frontend-only CSS change), `npm run build` (no imports or assets moved), e2e (no markup or
selector change).

**Screenshots** in `fuzz_reports/T-0860/`: `before-` and `after-{1920x1080,1366x768}-{official,ds,full}.png`. The
script is `shots.mjs.txt`. It ran against an isolated `scripts/e2e_server.py --port 8137` and vite `:5337`, with
seats 2–6 as EASY bots. Both servers are stopped. Seat 1 sits partly under the top bar in the clips; seats 2–6
show the change.

### Attempt 2

Cut short on the user's instruction: one inked-pixel measurement at 1920x1080 only. Dropped: 2560 shots, zoomed crops,
stamp seat and the new test assertions.

**Method.** Each seat was captured twice: once with the element shown, once with it set to `visibility: hidden`. The
pixels that change are that element's ink. Values are px from the seat's left edge. All six seats (saar, empyrean,
mentak, keleresa, deepwrought, ralnel) gave identical values. VP digits were set through the DOM.

| 1920x1080 | emblem | VP "0" | VP "1" | VP "10" | label | header "VP" | watermark |
|---|---|---|---|---|---|---|---|
| HEAD | 50.0 | 49.0 | 49.5 | 50.0 | 44.0 / 46.5 | 43.5 | 44.0 |
| attempt 1 | 46.0 | 45.0 | 45.5 | 46.0 | 45.0 / 55.5 | n/a | n/a |
| attempt 2 | **45.0** | **45.0** | **45.5** | **46.0** | 45.0 | 45.0 | 45.0 |

Gap between emblem and digit after attempt 2: 0.0 / −0.5 / −1.0, all within 1 px.

**Causes found:**
1. The emblem box sat on a half pixel: 85 px content minus 32 px gives x = 29.5, and it rasterised 0.5–1 px right.
2. Slider's digits ink about 1 px left of their advance box (side bearings plus 0.16 px inherited trailing
   tracking).
3. The header "VP" carried its own trailing tracking and was not offset for the colour bar.
4. The watermark used `left: 50%` (44).

**Fix (`PlayerDeck.module.css`):**
- `--seat-bar: 3px` and `--seat-edge: 1px` are declared on `.wrap`, next to `--l-seat`. They can't live on `.seat`
  because `.lhSeat` is its sibling in the ruler row.
- All four literal `3px` bar widths now use `--seat-bar`: the padding, the gradient stop, the `::after` width and the
  `.gauge` inset.
- `.seat` padding is now `8px var(--seat-edge) 8px var(--seat-bar)`. That gives an 84 px content box, so the emblem
  sits on whole pixels on axis 45, between the bar and the edge line.
- `.vp b`: `letter-spacing: 0` and `padding-left: 1px`.
- The `.seat::before` watermark uses `left: calc(50% + (bar − edge) / 2)`.
- `.lhSeat` gets the same padding, and its label gets `margin-right: -var(--ds-label-track)`.

The Passed stamp still inks at 43.5, out of this scope. `PlayerDeck.test.ts` is unchanged and does not assert
`--seat-bar`.

**QA:** `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx vitest --run src/domains/player/components/deck` 2/2
passed. Skipped on instruction: eslint (no TS changes), the 1366 and 2560 re-measures and crops. Raw diffs are in
`%TEMP%\opencode\t0860_ink` and are not archived. Servers on :8137 and :5337 are stopped.

Closed after attempt 2 without a second review pass - user asked to skip remaining checks and ship the exe (2026-12-21). Attempt 1 had reviewer CHANGES_REQUESTED (addressed: --seat-bar) and ponytail APPROVE.
