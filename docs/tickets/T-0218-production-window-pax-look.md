---
id: T-0218
title: Production window look for PAX Integrated Economy placement and the Trade Convoys row
status: done
owner: designer
scope: frontend
created: 2026-12-08
---

## Goal

The production window's new PAX parts look like the rest of the window: the Integrated Economy allowance, the
units marked to go to an adjacent system with their chosen destination, the map pick of that system, and the Trade
Convoys row. A player should see at a glance how many units may still go out and where each one is going.

## Context

- Logic ticket (committed): `docs/tickets/T-0215-pax-production-window-ie-trade-convoys.md` - its
  `### UI for the designer` section lists the components (`frontend/src/domains/production/IntegratedEconomy.tsx`,
  `TradeConvoysPrompt.tsx`, `ProductionOverlay.tsx` + `.module.css`) and the current plain look.
- Patterns already finished tonight: the Military Support row (`frontend/src/domains/strategy/cards/MilitarySupport.tsx`,
  T-0217) - reuse its row look for Trade Convoys. Same object, same component: unit chips, `PromissoryNote` chip,
  `PlayerTag`. Design system `frontend/src/ds/`; the PAX seal is the only PAX marker.
- Systems are picked only on the map; while picking, the map highlight must read clearly (reuse the existing pick
  highlight). Tone `docs/ANIMATIONS.md:22-35`: a marked unit may settle in; nothing pulses.
- Tests query by ARIA roles; keep the labels the T-0215 tests use.

## Steps

1. Integrated Economy section: allowance as "N of M" with clear remaining count; each marked unit shows its chip,
   the destination system name and (ground forces) the planet; one clear way to unmark.
2. Map pick state: the production window shows which unit is waiting for a destination; the map highlight of
   `destinations` is clear and calm.
3. Trade Convoys row styled like the Military Support row.
4. Tests: existing production tests stay green; add `+frontend/src/domains/production/IntegratedEconomy.look.test.tsx`
   for new structure.
5. Stills to `frontend/test-results/T-0218/` (free ports only, never :5173/:8000; stop servers after).

## Done when

- The production window's PAX parts read at a glance; stills show them in the full window.
- Tests: production vitest passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production
npx vitest --run src/domains/production
```

## Progress

- Done: IE section restyled (`IntegratedEconomy.tsx`, `.ie*` in `ProductionOverlay.module.css`), Trade Convoys
  row in the Military Support look (`TradeConvoysPrompt.tsx`), `colorAlias` passed from `ProductionOverlay.tsx`,
  `IntegratedEconomy.look.test.tsx` added. tsc/eslint/vitest green (34 tests).
- Done: stills taken (temporary harness deleted, temporary `export` of `ProductionWindow` reverted, servers
  stopped), QA re-run green, `## Result` written.

## Out of scope

- Any `src/**` backend file; logic of the placement (T-0215); other windows.

## Result

Changed files (all `frontend/src/domains/production/`):

- `IntegratedEconomy.tsx`: head row = PAX seal (`PaxSeal`, "PAX technology") + "Integrated Economy" + an
  allowance meter `N of M` with one pip per unit and "K left" / "all sent" (`role="status"`, name
  "N of M sent next door, K left"). The T-0215 lead line is kept word for word. Cart lines are a list: each row
  shows the same `Unit` sprite as the unit cards (sized by `--unit-fit`), `N× Name`, and on the right its
  controls. Idle row: "stays in <home>" + dashed "Send next door" (accessible name unchanged:
  `Send N× Name next door`). Picking row: player-colour edge, `role="status"` hint "Click a highlighted
  system/planet you control there on the map." and a new Cancel (`Stop choosing a destination for <Name>`).
  Marked row: left rule in the player colour, `→ <System> · space|<Planet>`, "· K stays home" when only part
  of the line goes, and −/+/× round buttons (same labels; × tinted red, titled "Keep <Name> in <home>").
  A ground line with nowhere to land says "No adjacent planet of yours to land on" in the row. New optional
  prop `colorAlias`.
- `ProductionOverlay.tsx`: passes `colorAlias` (one line).
- `TradeConvoysPrompt.tsx`: the Military Support row (T-0217): `PlayerTag` + "can play" + `PromissoryNote`
  ticket chip + "before the first unit of this production.", timing line under it, footer-size button.
  Group/button names unchanged.
- `ProductionOverlay.module.css`: `.ie*` block rewritten, `.noteRow` now the MS row (`--ds-ground`, `--ds-h10`
  border), centred under the technologies row, max 760 px.
- New `IntegratedEconomy.look.test.tsx` (4 tests): meter text before/after marking + PAX seal; one listitem
  per cart line with its own destination/return; picking status text for system then planet + Cancel clears
  the map pick; blocked ground row reason + disabled send.

Tone (docs/ANIMATIONS.md:22-35): one motion only - a marked row settles in once (opacity 0.55→1, 2 px rise,
0.45 s ease-out, no overshoot); pips and row colours change by a 0.35 s fade. The picking row is a steady
edge, nothing pulses or glows; `prefers-reduced-motion` removes both. One tone: the player colour.

QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` - no errors; `npx eslint src/domains/production`
- no issues; `npx vitest --run src/domains/production` - 4 files, 34 tests passed.

Stills (`frontend/test-results/T-0218/`, temporary Vite harness on :5391 + throwaway `scripts/e2e_server.py`
on :8391 for sprites; harness deleted, both servers stopped): `01-window-cart-not-sent.png` (full window,
Trade Convoys row under the header), `02-ie-idle-closeup.png`, `03-ie-picking-system.png`,
`04-ie-marked-and-picking-planet.png`, `05-ie-all-sent.png`, `06-window-all-sent.png`,
`07-trade-convoys-row.png`. In the harness the home tile name did not resolve, so the stills read
"stays in 000"; a real game shows the system name.

Skipped: `npm run build` (no asset/Vite change; new imports are existing modules covered by tsc); backend QA
(no backend change); the map highlight during a pick was not captured (no map in the harness; it is the
unchanged `useMapTargets` highlight from T-0215).

For the orchestrator: Cancel on the picking row is a new control (the ticket asked for a visible waiting
state; without it the only way out was picking another line). When the system and planet share a name, the
row reads "Wellon · Wellon" - left as data.
