---
id: T-0217
title: Look of the new PAX rows - placed relics and throne tokens, Emergency Session, blocked Mecatol point, Military Support
status: done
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

## Progress

- Done: PaxHoldings restyle (seal head, chip column, holder list with PlayerTag + count), AgendaHistory
  quiet rows (`data-quiet`, PAX seal on Emergency Session), Imperial law notice (`role="note"`),
  Military Support row (ticket chip + footer-size button); tests extended + `PaxHoldings.look.test.tsx`.
- Done: QA green, stills taken, temporary harness removed, `## Result` written.

## Result

Changed files (all `frontend/src/`):

- `domains/player/components/PlayerCardShared/PaxHoldings.tsx` + `.module.css`: a hairline-topped block headed
  by the PAX seal (`PaxSeal`, "PAX component") and a gold "PAX holdings" title. Sub-labels in the panel's muted
  label type; chips sit in the rack's half column so they line up under the relics/notes above; the relic note
  is a muted italic detail. Token holders are a list (`Token holders`), each item a `PlayerTag` (faction icon,
  player colour) plus a tabular `×N`; the item's aria-label keeps "<name>: N control token(s)".
- `domains/agenda/AgendaHistory.tsx`, `AgendaOverlay.module.css`: vetoed, discarded and Emergency Session rows
  share one quieter row type (`data-quiet`: name in normal ink, italic muted note); Emergency Session adds a
  14 px PAX seal before its name.
- `domains/strategy/cards/Imperial.tsx`, `StrategyPrompt.module.css`: blocked point = the score hint plus a calm
  `role="note"` notice ("Mecatol Rex point blocked") in the law tone (gavel icon, thin left rule, faint tint);
  generic wording (the prompt has no law name); "draw 1 secret objective" bold like the normal line.
- `domains/strategy/cards/MilitarySupport.tsx`: the note shows as the `PromissoryNote` ticket chip (fallback
  bold name if data is missing); the button uses the footer's default size; the dangling "here" was dropped.
- Tests: new `PaxHoldings.look.test.tsx`; `TablePanels.paxTokens.test.tsx` now queries the holder listitem by
  name (markup moved); one extra role assertion each in `AgendaHistory.emergency`, `Imperial.blocked`,
  `MilitarySupport.prompt` tests.

Tone (docs/ANIMATIONS.md:22-35): no motion added at all; one muted tone per notice (law purple, relic gold);
no glow (seal shadow removed at these sizes), no pulse.

Stills (`frontend/test-results/T-0217/`, rendered by a temporary Vite harness on :5391 with the proxy aimed at a
dead port, harness deleted, server stopped): `01-player-panel-pax-holdings.png` (Cards in play beside Planets and
Hand), `02-agenda-history-emergency.png` (with a resolved, vetoed and discarded row),
`03-imperial-blocked-mecatol.png`, `04-military-support-row.png` (in the Imperial secondary window).

QA: `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/domains/player src/domains/agenda
src/domains/strategy` exit 0; `npx vitest --run src/domains/player src/domains/agenda src/domains/strategy`
23 files / 133 tests passed. Skipped: `npm run build` (no imports/assets/Vite config moved), backend QA (no
backend change).

For the orchestrator: in the narrow sidebar ("Holdings" block) and in the panel the token holders wrap under the
note chip when the row is too narrow - intended. `PlayerCardSidebar` placement was not captured in a still.
