---
id: T-0317
title: The hand and the reaction banner show "queued - resolves in order" for a card played during a pause
status: done
owner: builder
scope: frontend
created: 2026-12-10
---

## Goal

A player who drags a card (or plays a note / component) during a protective pause sees at once that it is queued and
will resolve after the pause in the rules' order, not lost and not resolved yet. The queued card is marked in the
hand and cannot be dragged again. Other players see nothing. User decision 2026-12-10 (backend T-0316).

## Context

- Web-data from T-0316: the viewer's own `queuedPlays: [{kind, id, name}]`; nothing for others. Types to extend:
  `frontend/src/entities/data/types.ts:1077-1100` (`ReactionPauseData`) or the game-state type next to it - follow
  where T-0316 put the field.
- Banner: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx:24-139` (text `:103-107`,
  side block `:109-136`), its test `ReactionPauseBanner.test.tsx`.
- Hand: drag path `HandCard.tsx:302` (`draggable`), `:374-382` (`onPlay`), `BottomHandDock.tsx:455`,
  `ActionCardPlayModal.tsx:71,103`, `frontend/src/api/useBoardEditor.ts:567-587`. Promissory notes reuse the
  `PromissoryNote` chip (AGENTS.md: same object = same component).
- Copy (English): banner line "Your card is queued - cards resolve in turn order after this pause."; hand chip
  "Queued". Use existing design-system text roles (`frontend/src/ds/`), 12 px floor (T-0295..T-0299).
- A play returned to hand (T-0316 notice) shows in the existing Reactions notices list (`R54.md:76`); no new panel.
- Tests query by ARIA roles.
- T-0298 / T-0299 touch the same folders' styles: start after they are committed.

## Steps

1. Types + selector for the viewer's queued plays.
2. `ReactionPauseBanner.tsx` - the queued line when the viewer has a queued play.
3. Hand card / note chip - "Queued" state: not draggable, visually marked, accessible name includes "queued".
4. Tests: banner shows the line only with a queued play; a queued hand card is not draggable; nothing renders from
   another player's queue.

## Done when

- During a pause, a played card shows as queued in the hand and the banner; it cannot be played twice.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/entities/data
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Backend (T-0316); withdrawing a queued play; trailer files.

## Result

Backend contract (read-only, `src/api/web_game.py`): top-level `queuedPlays: [{kind, id, name}]`
on the game-state document, viewer-only (projected); kinds `action_card` / `promissory` /
`component` (component id `"<kind>:<component>"`).

Changed files:

- `frontend/src/entities/data/types.ts` — `QueuedPlayData` type + `GameState.queuedPlays?`
  next to `reactionPause`.
- `frontend/src/domains/game-shell/components/BottomHandDock/queuedPlays.ts` (new) — selector
  mapping backend kinds onto hand tabs (`action_card`→actions, `promissory`→notes,
  `component`→relics by full and bare id); empty/missing queue (other players) marks nothing.
- `.../BottomHandDock.tsx` — reads `useGameState(gameId).queuedPlays`, passes `queued` to each
  `HandCard` tile via the selector.
- `.../HandCard.tsx` — new `queued` prop/state: tag "Queued" with clock glyph, dashed edge
  (CSS), accessible name `"<name> (queued)"`, tooltip/quick-view line "Queued - it resolves in
  turn order after this pause.", `canDrag` forced false (no Play button either) so a queued
  card/note cannot be played twice. Covers action cards and promissory-note tiles (same
  component, per AGENTS.md).
- `.../BottomHandDock.module.css` — `.card[data-queued]` dashed-edge style (tag text stays on
  `--text-micro`, 12 px floor).
- `.../ReactionPauseBanner.tsx` — when the viewer's `queuedPlays` is non-empty, the banner line
  is "Your card is queued - cards resolve in turn order after this pause." (in the existing
  floored `<small>` text role of the banner).
- Tests: `HandCard.test.tsx` (+3: queued card not draggable / Queued tag / no Play button;
  queued note tile; not-queued control), `ReactionPauseBanner.test.tsx` (+2: queued line shown
  only with a queued play; empty queue = nothing for others), `queuedPlays.test.ts` (new, +2
  selector tests incl. empty queue). All query by ARIA role.

QA (inside `frontend/`, this session):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/entities/data` — exit 0.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/styles` — 14 files,
  57 tests passed (includes `src/styles/minFontSize.test.ts`, the 12 px floor guard).
- Re-run after test-id cleanup: the three touched test files + `minFontSize.test.ts` — 4 files,
  26 tests passed.

Skipped: none of the ticket QA. No backend touched; `ActionCardPlayModal` untouched (the queued
tile never opens it: not draggable and no Play button).

### Anti-vacuity

Test: `HandCard.test.tsx > queued (RULES.md 54.17): marked Queued, not draggable, no Play button,
name includes queued`.

- With the production guard (`!queued &&` in `canDrag`) temporarily removed by edit (only my own
  file): **1 failed** — `expect(element).toHaveAttribute("draggable", "false")` at
  HandCard.test.tsx:70, actual `draggable="true"` (9 tests: 1 failed, 8 passed).
- Guard restored: the same file green (9/9), and green again in the full folder run above.

Open questions: none.
