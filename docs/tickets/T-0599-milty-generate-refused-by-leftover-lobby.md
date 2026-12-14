---
id: T-0599
title: Milty "Generate draft" refused with "This lobby is not a Milty lobby" when an older lobby draft is stored
status: in-progress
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
