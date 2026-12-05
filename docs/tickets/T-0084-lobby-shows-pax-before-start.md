---
id: T-0084
title: Network lobby shows the PAX choice before the game starts
status: open
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

In a network lobby every guest sees whether the host's game will be PAX (and how many Shard of the Throne copies)
before the game starts, not only after it exists. Today the lobby draft carries no PAX field, so guests see the PAX
badge only once the game is created (T-0080 `## Result`).

## Context

- Decision 2026-12-05 (`docs/plans/pax-dodatek-plan.md` "Potwierdzone"): PAX badge visible to all players in the
  lobby and in the game.
- T-0075: `/game/new` takes `pax`, `pax_shard_copies`. T-0080: host's setup switch, `PaxBadge`
  (`frontend/src/shared/ui/PaxBadge.*`), `domains/setup/useSetupStore.ts`.
- Find the lobby draft model and its route/broadcast in `src/api/` (lobby/setup routers) — the draft is host-owned
  state; its mutating route must keep `HostOnly` / `actor` (`tests/test_actor_guard.py`).

## Steps

1. Backend lobby draft: add `pax: bool` and `pax_shard_copies: int` (1-3), host-only update, broadcast like other
   draft fields; the game created from the draft uses them.
2. Frontend: the host's PAX switch and Shard chips update the draft; guests render `PaxBadge` (and the copies) from
   the draft.
3. Tests: pytest — a guest cannot change the draft PAX field (403/422), the created game matches the draft;
   vitest — a guest's lobby shows the badge when the draft has `pax: true`.

## Done when

- A guest sees "PAX 1.0" in the lobby as soon as the host switches it on.

## QA

```bash
uv run pytest -q tests/test_actor_guard.py tests/test_lobby_discovery.py <the lobby/setup test file you extend>
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/setup
```

## Out of scope

- PAX card effects, visual design (T-0081), `docs/rules/*`.
