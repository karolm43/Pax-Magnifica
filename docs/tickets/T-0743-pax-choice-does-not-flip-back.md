---
id: T-0743
title: PAX DLC choice is one remembered setting - it never flips back to off by itself
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

When the player turns PAX 1.1 on - in the main menu tile or in the lobby creator - it stays on: the next lobby, a
reload and a network sync all show it on until the player turns it off. The menu tile's text tells the truth (today
it says "On by default for every new game you host" while the default is off).

## Context

- User decision 2026-12-19 (Polish): "niech tak się nie odznacza" (it must not uncheck itself). v1 ships official only
  (T-0742), so the default stays **off**; only the "flips back" bugs are fixed here. Director interpretation: the
  creator toggle and the menu tile are the same remembered choice (`settings.paxDefault`).
- Paths that drop the choice today:
  - creator reset on every open: `frontend/src/pages/StartScreen.tsx:88-90` `setup.reset()` ->
    `frontend/src/domains/setup/useSetupStore.ts:404-410` `initialPax()` from `settings.paxDefault`, seeded `:416` -
    a toggle made only in the creator is lost on the next lobby;
  - network sync fallbacks to `false`: `frontend/src/domains/network/setupSync.ts:322-326` `draftPax(d)` maps a
    missing field to `false`; `:478-480` role fallback `{ pax: false, ... }` without a draft; applied `:503`; only the
    host sends `pax` (`:697`);
  - edit mode locks the switch: `frontend/src/domains/setup/creator/LobbyCreator.tsx:517,528`.
- Default and copy: `frontend/src/state/appStore.ts:80` (`paxDefault: false`), `:136`; menu tile
  `frontend/src/pages/MainMenu.tsx:273-281` (copy `:279`); tile component `frontend/src/shared/ui/PaxDlcTile.tsx`.
- Backend: `src/api/routers/game.py:510-513` (`request.pax`), `frontend/src/api/useNewGame.ts:178`.
- Tests: `frontend/src/domains/setup/useSetupStore.test.ts`, `frontend/src/domains/network/setupSync.test.ts`,
  `frontend/src/domains/network/setupSyncRace.test.tsx`, `frontend/src/domains/setup/creator/LobbyCreator.test.tsx`,
  `frontend/src/pages/MainMenu.test.tsx`.

## Steps

1. `frontend/src/domains/setup/creator/LobbyCreator.tsx` / `useSetupStore.ts` - the host's creator toggle also writes
   `settings.paxDefault` (one remembered choice); R44.5c keeps PAX fixed once the lobby is open (user decision
   2026-12-19, attempt 2): edit mode locks the PAX switch and `paxShardCopies` for everyone incl. the host with a
   short hint ("Fixed once the lobby is open."), reusing the existing locked-control pattern. Guests stay read-only.
2. `frontend/src/domains/network/setupSync.ts` - a draft without a `pax` field keeps the local value instead of
   forcing `false`; the role fallback uses `settings.paxDefault` for the host.
3. `frontend/src/pages/MainMenu.tsx:279` - copy "Off by default. When on, every new game you host includes PAX 1.1."
   (`PaxDlcTile` look is T-0744's).
4. Tests: creator toggle on -> `setup.reset()` -> still on; draft without `pax` keeps on; host sees the PAX switch
   locked in edit mode (remembered value shown, never flipped to false); guest cannot; menu copy.

## Done when

- Manual: turn PAX on in the creator, leave, open Play again -> on; reload -> on; menu tile -> on.
- Tests of step 4 pass; `### Anti-vacuity`: restore the `false` fallback in `draftPax` and its test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network src/pages src/state
npx vitest --run src/domains/setup src/domains/network src/pages src/state
```

## Out of scope

- Where and how the PAX information looks in the menu (T-0744, designer).
- Backend content sets, `assets/enabled_sources.json`, the default value (stays off).

## Result

Changed files:
- `frontend/src/domains/setup/useSetupStore.ts` - `setPax` writes `settings.paxDefault` (one remembered host choice); `reset()` keeps it via `initialPax()`.
- `frontend/src/domains/setup/creator/LobbyCreator.tsx` - creator PAX toggle writes `settings.paxDefault`; PAX + Shard section is editable in the host's edit mode (no longer in the fixed `disabled={fixed}` group); guests still never see the editor.
- `frontend/src/domains/setup/room/SettingsColumn.tsx` - edit-mode save propagates changed PAX / Shard copies to the setup store; hint mentions PAX.
- `frontend/src/domains/network/setupSync.ts` - `draftPax` exported; a draft without a boolean `pax` keeps the local value (no forced `false`); the role fallback before the first draft uses `settings.paxDefault` for the host (guest stays `false`).
- `frontend/src/pages/MainMenu.tsx` - copy `Off by default. When on, every new game you host includes PAX 1.1.`
- Tests: `useSetupStore.test.ts`, `LobbyCreator.test.tsx`, `LobbyRoom.test.tsx`, `setupSync.test.ts`, `setupSyncRace.test.tsx`, `MainMenu.test.tsx` (ARIA-role queries throughout).

QA commands run in this session:
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `cd frontend; npx eslint src/domains/setup src/domains/network src/pages src/state` -> No issues.
- `cd frontend; npx vitest --run src/domains/setup src/domains/network src/pages src/state` -> PASS (668) FAIL (0).
- `uv run pytest -q tests/test_tickets.py` -> 6 passed.

Skipped:
- Manual browser walkthrough not run (no app/browser session); covered by store/component tests.
- No e2e/Playwright run (parallel T-0738 edits `frontend/src`; none required by this ticket's QA).

### Anti-vacuity

Each failure was reproduced by temporarily editing only my own file, then restored and re-run green:

1. `setupSync.test.ts > draftPax (T-0743) > a draft without a pax field keeps the local choice instead of forcing off`
   - Reverted `draftPax` to `pax: d.pax === true`: failed `expected { pax: false, paxShardCopies: 2 } to deeply equal { pax: true, paxShardCopies: 2 }` (`setupSync.test.ts:229`).
   - Restored; green in the final full run above.
2. `LobbyCreator.test.tsx > (create) switching PAX in the creator is remembered for the next lobby (T-0743)` and `(edit) the host can still switch PAX in edit mode before the game starts (T-0743)`
   - Removed the `updateSettings({ paxDefault })` call in `LobbyCreator`'s PAX `onChange`: both failed `expected false to be true` (`LobbyCreator.test.tsx:313`, `:475`).
   - Restored; green in the final full run above.
3. `LobbyCreator.test.tsx > (edit) disables the fixed fields with the reason and keeps points editable` and `the host can still switch PAX in edit mode before the game starts (T-0743)`
   - Restored `disabled={fixed}` on `PaxDlcTile`: both failed `expected element not to have attribute "data-disabled"` (`LobbyCreator.test.tsx:456`, `:471`).
   - Restored; green in the final full run above.
4. `setupSyncRace.test.tsx > setup sync under latency > the host's lobby role falls back to the remembered PAX default before the first draft (T-0743)`
   - Reverted role fallback to `pax: false`: failed `expected false to be true` (`setupSyncRace.test.tsx:181`).
   - Restored; green in the final full run above.
5. `LobbyRoom.test.tsx > the host can flip PAX from Game settings before the game starts (T-0743)`
   - Removed the edit-mode PAX propagation in `SettingsColumn.saveCreator`: failed `expected false to be true` (`LobbyRoom.test.tsx:219`).
   - Restored; green in the final full run above.
6. `useSetupStore.test.ts > PAX remembered choice (T-0743) > setPax writes the remembered default so reset keeps the choice`
   - Reverted `setPax` to `set({ pax: value })`: failed `expected false to be true` (`useSetupStore.test.ts:492`).
   - Restored; green in the final full run above.
7. `MainMenu.test.tsx > describes the PAX switch truthfully: off by default (T-0743)`
   - Reverted description to `On by default for every new game you host.`: failed `Unable to find an element with the text: Off by default. When on, every new game you host includes PAX 1.1.` (`MainMenu.test.tsx:176`).
   - Restored; green in the final full run above.

Open questions / blockers:
- Backend still refuses changing `pax` / `paxShardCopies` after a lobby draft exists (`FIXED_AFTER_OPEN` in `src/api/lobby_draft.py`, covered by `tests/test_lobby_draft_settings.py`). The frontend edit-mode switch is now enabled and saves to the store (host only; guests read-only), but in a live networked lobby the `PATCH /lobby/draft` will be answered 422 "The pax is fixed when the lobby opened." and `useSetupSync` will revert to the server draft. Allowing the host to flip PAX until the game starts needs a backend change (`src/api/lobby_draft.py` / `src/api/seats.py` + that backend test) outside this ticket's owned files.

### Attempt 2

User decision 2026-12-19: keep R44.5c - PAX (and `paxShardCopies`) is fixed once the lobby is open; backend
`FIXED_AFTER_OPEN` stays unchanged. Frontend attempt 1's edit-mode unlock is reverted accordingly.

Changed in attempt 2:
- `frontend/src/domains/setup/creator/LobbyCreator.tsx` - the PAX + Shard section is back inside
  `<FixedGroup disabled={fixed} reason="Fixed once the lobby is open.">` with `disabled={fixed}` on `PaxDlcTile`;
  the switch and Shard radios are locked in edit mode for everyone including the host. The create-mode toggle still
  writes `settings.paxDefault`, and edit mode still shows the store's remembered value (never forced to `false`).
- `frontend/src/domains/setup/room/SettingsColumn.tsx` - edit-mode save again commits only the editable fields
  (points, undo, clock, Random map + speaker); PAX / Shard propagation removed; hint no longer claims PAX changes.
- `LobbyCreator.test.tsx` / `LobbyRoom.test.tsx` - edit-mode tests expect the PAX switch locked (`data-disabled`),
  the "Fixed once the lobby is open." hint, locked Shard radios, and the remembered/on value still shown after a
  click attempt and Save. Creator create toggle -> `setup.reset()` -> on, `draftPax` missing-`pax` keeps on, role
  host fallback to `settings.paxDefault`, guest read-only and menu copy tests are unchanged.

QA (attempt 2, this session):
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `cd frontend; npx eslint src/domains/setup src/domains/network src/pages src/state` -> No issues.
- `cd frontend; npx vitest --run src/domains/setup src/domains/network src/pages src/state` -> PASS (668) FAIL (0).
- `uv run pytest -q tests/test_tickets.py` -> 6 passed.
- No e2e run (parallel frontend work); manual browser walkthrough not run (covered by store/component tests).

Anti-vacuity (attempt 2):
- Temporarily removed `disabled={fixed}` from `PaxDlcTile` in `LobbyCreator.tsx`:
  - `LobbyCreator.test.tsx > (edit) the host sees PAX locked in edit mode and the remembered value stays shown (T-0743 attempt 2)` failed `expected element to have attribute "data-disabled"` / `Received: null` (`LobbyCreator.test.tsx:475`).
  - `LobbyRoom.test.tsx > the host sees PAX locked in Game settings and the remembered value stays on (T-0743 attempt 2)` failed the same assertion (`LobbyRoom.test.tsx:218`).
- Restored `disabled={fixed}`; final full suite green above (PASS 668, FAIL 0).
