---
id: T-0347
title: Reactions panel "How it works" copy matches quick windows being the default
status: done
owner: builder
scope: frontend
created: 2026-12-11
---

## Goal

The Reactions panel explains the windows as they work today: a window ends early once everyone has answered, at
a hidden random moment, and this is how every game works - not a host option the player has to know about.

## Context

- Found by the Opus review 2026-12-11 of `997a64c8` (T-0337) after T-0332 (`97a80e3d`) made quick windows the
  engine default for every game.
- Copy today: `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.tsx:333-340` - ":336"
  "Windows last the same time for everyone, so nobody can tell what you chose." (no longer true with quick
  close) and ":337-338" "The host turned on Quick windows: ..." (it is the default now).
- Keep the no-leak promise accurate (`docs/tickets/QUEUE.md:118-128`): passes are private until the window ends;
  the end moment is random so it does not reveal anyone's hand. When the host explicitly turned quick windows
  OFF (`quickWindows === false`), say windows last their full time.
- English copy, humanizer register (plain words, no dashes, no stock AI words). Suggested:
  quick on - "A window ends early once everyone has answered, at a hidden random moment, so nobody can tell
  what anyone holds."; quick off - "Every window runs its full time, so nobody can tell what anyone holds."
- Test file next to the component (`ReactionSettings.test.tsx`); query by role/text.

## Steps

1. `ReactionSettings.tsx:333-340` - replace the paragraph with the two variants above.
2. `ReactionSettings.test.tsx` - assert each variant for `quickWindows` true/false; assert "The host turned on"
   is gone.

## Done when

- Panel copy matches both settings; tests green; no font size change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/TurnControls
```

## Out of scope

- Any behaviour change; banner copy (T-0334 done); backend.

## Result

- `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.tsx` ("How it works" paragraph at
  the former :333-340): replaced with the two suggested variants. `quickWindows === false` shows "Every window
  runs its full time, so nobody can tell what anyone holds."; otherwise (quick windows on, the engine default)
  it shows "A window ends early once everyone has answered, at a hidden random moment, so nobody can tell what
  anyone holds." The old "Windows last the same time for everyone..." sentence and the "The host turned on
  Quick windows: ..." sentence are gone. No behaviour, banner or font-size change.
- `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.test.tsx`: new test "How it works
  copy matches the quick windows setting" renders with `quickWindows`, asserts the quick-on sentence and the
  absence of the full-time sentence and of "The host turned on", then rerenders with `quickWindows={false}`
  and asserts the full-time sentence, the absence of the quick-on sentence and of "The host turned on".

### QA (run in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no output.
- `npx eslint src/domains/game-shell/components/TurnControls` - exit 0, no output.
- `npx vitest --run src/domains/game-shell/components/TurnControls` - 6 test files passed, 28 tests passed
  (`ReactionSettings.test.tsx`: 12 tests). Pre-existing React `act(...)` warnings on stderr, unchanged.
- Skipped: none of the ticket QA commands. Backend QA not applicable (frontend-only copy change).

### Anti-vacuity

- Temporarily reverted only the `ReactionSettings.tsx` hunk back to the old copy (edit tool), ran
  `npx vitest --run src/domains/game-shell/components/TurnControls/ReactionSettings.test.tsx -t "How it works copy matches"`:
  1 failed - `ReactionSettings.test.tsx:135` `screen.getByText(/A window ends early once everyone has answered.../)`
  threw (element not found).
- Restored the new copy and reran the full folder QA above: green, 28 passed.

Open questions: none.
