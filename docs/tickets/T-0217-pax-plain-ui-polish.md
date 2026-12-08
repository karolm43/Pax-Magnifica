---
id: T-0217
title: Look of the new PAX rows - placed relics and throne tokens, Emergency Session, blocked Mecatol point, Military Support
status: open
owner: designer
scope: frontend
created: 2026-12-08
---

## Goal

The PAX information added tonight with a plain look gets the same finish as the rest of the game: the player
panel's placed relics and Support for the Throne tokens, the Emergency Session row in the agenda history, the
blocked Mecatol Rex point in the Imperial window and the Military Support row in the strategy window. A player
should read each at a glance, and nothing should look like a debug line.

## Context

- Logic tickets (committed, each has a `### UI for the designer` section with file:line and the current look):
  `docs/tickets/T-0211-pax-agenda-imperial-windows.md` (Emergency Session row
  `frontend/src/domains/agenda/AgendaHistory.tsx`, Imperial hint `frontend/src/domains/strategy/cards/Imperial.tsx`),
  `docs/tickets/T-0212-pax-throne-tokens-placed-relics.md`
  (`frontend/src/domains/player/components/PlayerCardShared/PaxHoldings.tsx` + `.module.css`),
  `docs/tickets/T-0214-pax-military-support-hyperlane-prompts.md`
  (`frontend/src/domains/strategy/cards/MilitarySupport.tsx`).
- Design system `frontend/src/ds/`; the PAX mark is the only PAX marker (`shared/ui/PaxCardMark.tsx`, `PaxSeal`); no
  "ABS"/"BSP" badges (user decision). Same object, same component: relic chip, `PromissoryNote` chip, `PlayerTag`.
- Tone: `docs/ANIMATIONS.md:22-35`. Motion here is optional and minimal (a row may settle in; nothing pulses).
- Tests query by ARIA roles; keep the existing aria labels the logic tests use.

## Steps

1. `PaxHoldings` — a compact block that fits the player panel's existing sections (labels, spacing, chip sizes);
   token counts as the game's token visuals or a clean count, holder colour via `PlayerTag`/faction colour.
2. `AgendaHistory` — the Emergency Session row reads as a distinct, quieter row type (e.g. a small marker and muted
   text), consistent with vetoed/discarded rows.
3. `Imperial` — the blocked point reads as a clear but calm notice (law name if available in the prompt; otherwise
   the generic wording), the secret-objective draw emphasised like the normal draw line.
4. `MilitarySupport` row — sits in the strategy window like the other window rows; the note chip and button
   aligned with the window footer style.
5. Tests: keep all existing tests green; add `+frontend/src/domains/player/components/PlayerCardShared/PaxHoldings.look.test.tsx`
   for any new structure (roles/labels), and update the other test files only if markup moved.
6. Stills to `frontend/test-results/T-0217/` (free ports only, never :5173/:8000).

## Done when

- All four rows match the surrounding UI; stills show each next to its neighbours.
- Tests: existing + new vitest pass.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player src/domains/agenda src/domains/strategy
npx vitest --run src/domains/player src/domains/agenda src/domains/strategy
```

## Out of scope

- Any `src/**` backend file; the production window (T-0215 in flight); `domains/offers/**`; map and KeyMoments.
