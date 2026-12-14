---
id: T-0599
title: Milty "Generate draft" refused with "This lobby is not a Milty lobby" when an older lobby draft is stored
status: done
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

Creating a Milty lobby always works: "Generate draft" in the creator never fails because of a lobby draft left over
from an earlier lobby (Random or Milty) on the server or in `saves/`.

## Context

- User report 2026-12-14: "I cannot open the Milty draft - it says the lobby is not a Milty draft although it is".
- Cause (orchestrator, read from code): `POST /lobby/milty/generate` reads the stored lobby draft and refuses when it
  exists with `lobbyType != "milty"` (`src/api/routers/lobby_milty.py:420-432`); settings are resolved from the
  stored draft too (`_resolve_settings`, T-0534 attempt 2). The creator calls generate BEFORE it opens/resets the
  lobby and PUTs the Milty draft - that happens only at accept (`frontend/src/domains/setup/creator/miltyAccept.ts`,
  T-0535). A leftover Random draft (persisted in `saves/` via `seats.py`) therefore blocks generate. E2E specs start
  from an empty state and close leftovers first (`closeLeftoverLobby`), so they never hit it.
- Rules: R44 44.5c/44.5d (host-only preview; every Milty setting fixed at open; preview invisible to guests).

## Steps

1. Reproduce in a test first: stored Random draft (and a stored, already-accepted Milty draft from an old lobby) ->
   creator flow -> generate must succeed for the new Milty lobby.
2. Fix so the stored settings stay authoritative and the preview stays host-only: preferred - the creator opens the
   lobby unlisted with `reset` and PUTs the Milty draft (lobbyType + miltySettings) BEFORE the first generate, then
   generate/reroll/accept run against it and listing happens after accept (keep `runMiltyAccept`'s guarantees; the
   lobby must not be listed or joinable-visible before accept). If you find a cleaner server-side fix that keeps the
   guarantees (e.g. generate on a closed/absent lobby ignores a stale draft), describe it in the Result.
3. "Back to the creator" from the preview and a failed accept must not leave a listed lobby behind (T-0535 rules).

## Done when

- New tests (API and frontend) fail before the fix and pass after; existing Milty tests and e2e stay green.

## QA

```bash
uv run pytest -q tests/test_lobby_milty.py tests/test_lobby_draft_settings.py tests/test_network_game.py
uv run ruff check src/api tests/test_lobby_milty.py
uv run mypy src/api tests/test_lobby_milty.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network src/pages
npx vitest --run src/domains/setup src/domains/network src/pages
npm run e2e -- milty-draft
```

## Out of scope

- Look (T-0537), draft rules, Random lobby behaviour.

## Result

Two complementary fixes (the ticket's preferred frontend sequence, plus a
narrow server-side stale-draft rule):

- **Creator prepares before the first generate (preferred route):** new
  `runMiltyPrepare` (`miltyAccept.ts`) commits the settings, opens the lobby
  with `reset` INVITE-ONLY and PUTs the Milty draft (storing `miltySettings`)
  BEFORE the first generate; concurrent calls share one in-flight sequence
  and a failed PUT closes the lobby again. `LobbyCreator.generateDraft`
  awaits the new optional `onPrepareMilty` before `onGenerateMilty` (rerolls
  in the preview do not re-prepare); a prepare failure shows the error and
  generate never runs. "Back to the creator" awaits the new optional
  `onDiscardMiltyPreview` before leaving the preview, and StartScreen's
  creator cancel discards too — both close the prepared lobby, so neither
  leaves a listed (or half-open unlisted) lobby behind; failed accept keeps
  the T-0535 close-and-propagate behaviour and clears the prepared flag.
  Listing still happens only in `runMiltyAccept` after a successful accept;
  the proposal is never stored by prepare, so the preview stays host-only
  (generate remains stateless). A regenerate after Back re-prepares (reset
  + PUT), so edited settings are never blocked by the previous prepare.
- **Server: a CLOSED lobby's draft is stale.** `POST /lobby/milty/generate`
  now treats a stored draft as absent when the lobby is not open
  (`ctx.seats.network` is False — `close` keeps the draft in the save, which
  is exactly the leftover the host meets in the creator, where "Create
  lobby" is offered only when no lobby is open). A LIVE lobby is untouched:
  its stored `miltySettings` stay authoritative, a live Random lobby still
  refuses (422 "not a Milty"), and an accepted live Milty draft stays fixed.
  Accept still requires the live Milty draft the creator PUTs.

Changed files: `src/api/routers/lobby_milty.py`, `tests/test_lobby_milty.py`,
`frontend/src/domains/setup/creator/{miltyAccept.ts,LobbyCreator.tsx,MiltyPreview.tsx}`,
their tests (`miltyAccept.test.tsx`, `LobbyCreator.test.tsx`),
`frontend/src/pages/StartScreen.tsx`, `frontend/e2e/milty-draft.e2e.ts`, this ticket.

### Anti-vacuity

Written first, run failing BEFORE the fix, then production change disabled
again after the fix (edit-tool revert of my own hunks only), run failing,
restored, run green:

- API `test_generate_ignores_leftover_draft_of_a_closed_lobby`: before fix
  `AssertionError: {"detail": "This lobby is not a Milty lobby."}` (422 !=
  200) at `tests/test_lobby_milty.py:335`; same failure with the server
  hunk disabled post-fix; green after restore. The partner tests
  (live Random still refused; creator pre-open sequence over a leftover)
  passed throughout as guards.
- Frontend `prepares the new Milty lobby (open + PUT) BEFORE the first
  generate (T-0599)`: before fix the order was `["generate"]` (prepare prop
  ignored) and `runMiltyPrepare` was `not a function` (6 new tests failed);
  with the prepare call commented out post-fix: `expected [ 'generate' ] to
  deeply equal [ 'prepare', 'generate' ]`; green after restore (28/28 in
  the two creator test files).

### QA

- `uv run pytest -q tests/test_lobby_milty.py tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py` — 491 passed.
- `uv run ruff check src/api tests/test_lobby_milty.py` — clean.
  `uv run mypy src/api tests/test_lobby_milty.py` — clean (88 files).
- `npx tsc --noEmit -p tsconfig.app.json` — clean.
  `npx eslint src/domains/setup src/domains/network src/pages` — clean
  (after fixing one `no-misused-promises` on the preview Back handler).
- `npx vitest --run src/domains/setup/creator src/domains/network src/pages/StartScreen` — 125 passed (16 files; no StartScreen test file exists).
- `npm run e2e -- milty-draft` — 3 passed, including the new "generate
  works from a leftover Random lobby draft" case (seeds an open Random
  lobby + draft, closes it, then drives the creator UI to an accepted
  Milty lobby). First run of the new case raced the accept reset+PUT in
  its final assertion; the test now polls the lobby view. One retry was
  needed because :8100 was briefly held by the previous run's e2e server
  (verified by command line; it exited on its own before the retry).

Skipped: none of the prescribed QA. No full-suite run (per instructions).
Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (no slice leak — confirmed):

1. **Prepared lobby is no longer joinable or listed before accept.**
   New central predicate `lobby_draft.milty_preparing(draft)` (Milty draft
   with no accepted `milty` key). `SeatRegistry.join` refuses with 422
   "The host is still preparing the Milty draft." while it holds, and
   `lobby_discovery._build_ad_snapshot` returns `None` for such a draft —
   that one snapshot feeds both the UDP discovery ad and the own-server
   entry of `GET /lobbies`, so the preparing lobby is excluded from both
   (the host's own view of the lobby is unaffected). After accept the
   `milty` key exists and join/listing work as before; a live Random lobby
   is untouched (guard test). Existing Milty tests that joined before
   accept were reordered to join after accept (helper `_accepted_client`
   and the inline cases); the host-only/invisible test now asserts the
   unauthenticated remote caller is refused pre-accept and that the
   accepted slices become public to the joined guest afterwards.
2. **Cancel during an in-flight prepare/generate cannot orphan the lobby.**
   StartScreen now tracks a `MiltyPrepareState` (in `miltyAccept.ts`):
   the prepare wrapper registers its in-flight promise, and the new
   `discardPreparedMilty` awaits it (swallowing a failed prepare, which
   already closed its lobby) before closing — so Back/cancel mid-prepare
   closes the lobby the prepare went on to open. The creator's Back button
   is also disabled while `busy || generating`.
   - Nit: `opened` clears only after a successful close; concurrent
     discards share the single in-flight discard promise, and a failed
     close keeps `opened=true` so a later discard retries.
   - Nit: the regenerate-after-Back test now changes `sliceCount` 7 → 8
     between attempts and asserts the second prepare call (whose value
     the PUT is built from) and the second generate request both carry 8.

Anti-vacuity (attempt 2): new tests written failing first — API join
returned 200 with a token pre-accept (`assert 200 == 422`); frontend
`createMiltyPrepareState/discardPreparedMilty is not a function` and Back
not disabled. Post-fix, disabling `milty_preparing` (return False) failed
the API test the same way, commenting out discard's await-prepare failed
"awaits an in-flight prepare" (`close` called 0 times), and removing the
Back `disabled` failed "Back is disabled…"; all restored by editing my
own hunks and green again.

QA (attempt 2): `uv run pytest -q tests/test_lobby_milty.py
tests/test_lobby_draft_settings.py tests/test_network_game.py
tests/test_actor_guard.py` — 493 passed. `ruff check src/api
tests/test_lobby_milty.py` and `mypy src/api tests/test_lobby_milty.py`
— clean. Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean;
`npx eslint src/domains/setup/creator src/domains/network
src/pages/StartScreen.tsx e2e` clean; `npx vitest --run
src/domains/setup/creator src/domains/network src/pages/StartScreen` —
130 passed (16 files). `npm run e2e -- milty-draft network-game` —
6 passed. T-0537 designer hunks in `creator/**` untouched. Not committed.
