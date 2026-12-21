---
id: T-0858
title: Drag grip above the left-column strategy card is as wide as the card, not the whole column
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The grab bar (hand icon + pill) above my strategy card in the left column lines up with the card box under it
instead of sticking out to the full 300 px column width.

## Context

- User report 2026-12-21 with screenshot: "czemu nad karta strategii pasek przesuwania jest wiekszy niz box".
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:482-493` (`.dragGrip` over `.cards > .slot`).
- `TurnControls.module.css:11-21` `.cardZone` width `var(--slot-left-w)` (300 px, `frontend/src/styles/windowSlots.css:44`);
  `.dragGrip` `align-self: stretch` (`:44-71`); `.slot` width `calc(var(--card-h) * 0.74)` ~145 px (`:104-122`,
  `--slot-turn-cards-max` `windowSlots.css:67`). With 2 cards (two picks) the grip should span the cards shown,
  whatever the count.
- Compact mode `html[data-lh-max-940]` (`TurnControls.module.css:761-781`) puts the grip on the side - keep it working.
- Constraints: `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md`, the drag still works from the grip, ARIA unchanged.

## Steps

1. Baseline shots (1920x1080 and 1366x768, 1 card and 2 cards, compact mode).
2. Make the grip match the width of the card group beneath it.
3. Update tests/E2E selectors if any pin the grip width.
4. After shots, side by side in `## Result`.

## Done when

- Grip width equals the card group width (1 and 2 cards), both sizes; compact mode unchanged; drag still works.
- tsc, eslint, vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/TurnControls
```

## Out of scope

- Strategy card art, turn panel content.

## Progress

- `TurnControls.module.css:15-19,48` stretches the grip across the entire column. `:761-781` uses a compact flex row. No E2E grip selector. Next: capture the real card-zone JSX with Playwright (the shell audit only covers pre-game screens, `shell.audit.ts:2-6`), then centre a single intrinsic grid track on desktop.
- Eight baseline PNGs captured; grip drag passed in every case. Added the CSS contract at `cardZoneLayering.test.ts:79`. Next: demonstrate red against unchanged CSS, implement and check geometry.
- New test failed at `cardZoneLayering.test.ts:82` before the fix. Changed `TurnControls.module.css:17` to a centred grid and kept compact flex. Next: verify all eight layouts, drag and QA.
- Playwright confirmed matching edges and working grip drags, compact geometry unchanged (`TurnControls.module.css:762`). TypeScript and 51 tests passed. Removed temporary capture script; next: lint and compare compact PNG hashes.
- ESLint and diff check passed. All four compact PNG pairs match. Ready for review.

## Result

`frontend/src/domains/game-shell/components/TurnControls/TurnControls.module.css:17,764` centres a shared intrinsic grid track above the breakpoint and keeps the side grip in a flex row in compact mode. No markup, ARIA, drag handlers or E2E selectors changed.

Playwright Chromium rendered the card-zone JSX from `TurnControls.tsx:465-516` in isolation with `StrategyCardImage`, the real drag hook, theme and UI scaling. A pointer drag from the grip moved the zone in every case. Desktop grip and card group had identical left and right edges; compact before/after PNGs were byte-identical.

PNG paths relative to `fuzz_reports/T-0858/`:

| Viewport / scale / cards | Before | After | Grip width in screen px |
|---|---|---|---|
| 1920×1080 / 100% / 1 | `before-1920-top-1.png` | `after-1920-top-1.png` | 300 → 145.03 |
| 1920×1080 / 100% / 2 | `before-1920-top-2.png` | `after-1920-top-2.png` | 300 → 298.06 |
| 1366×768 / 75% / 1 | `before-1366-top-1.png` | `after-1366-top-1.png` | 225 → 101.47 |
| 1366×768 / 75% / 2 | `before-1366-top-2.png` | `after-1366-top-2.png` | 225 → 208.94 |
| 1366×768 / 100% / 1 | `before-1366-compact-1.png` | `after-1366-compact-1.png` | 18 |
| 1366×768 / 100% / 2 | `before-1366-compact-2.png` | `after-1366-compact-2.png` | 18 |
| 1920×1080 / 125% / 1 | `before-1920-compact-1.png` | `after-1920-compact-1.png` | 22.5 |
| 1920×1080 / 125% / 2 | `before-1920-compact-2.png` | `after-1920-compact-2.png` | 22.5 |

QA: all three commands above passed (10 files, 51 tests; React `act` warnings). `git diff --check` passed. Skipped pre-game shell audit in favour of targeted Playwright captures; no build or backend checks for CSS/test-only changes. No outstanding decisions.

### Anti-vacuity

Ran the new `cardZoneLayering.test.ts:79` test against unchanged HEAD CSS: 1 failed at line 82 (`display: grid` missing), 7 skipped by the name filter. The full folder passed after the fix. The CSS test guards the layout rules; Chromium measured the actual widths above.

Opus shot check: OK (fuzz_reports/T-0858/after-1920-top-1.png, after-1366-top-2.png) - grip edges match the card group.
Review: reviewer APPROVE, ponytail-reviewer APPROVE (nit: test pins pre-existing widths).
