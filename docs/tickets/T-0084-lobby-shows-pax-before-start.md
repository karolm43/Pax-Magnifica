---
id: T-0084
title: Network lobby shows the PAX choice before the game starts
status: done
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

## Result

### Changed files

- `src/api/lobby_draft.py` — draft now carries `pax` and `paxShardCopies`; host may patch both;
  guests stay outside the allowed patch keys (403); copies validated against the `pax.json`
  manifest range through `core.variants.validate_shard_copies` (422 on a bad value).
- `tests/test_network_game.py` — new test: guest reads the host's `pax`/`paxShardCopies`, guest
  patches are 403, an out-of-range copy count is 422, host toggles work, and the game created with
  the draft's PAX values is `pax-1.0` with the same copy count.
- `frontend/src/domains/network/setupSync.ts` — `LobbyDraft`/`Snapshot`/`LobbyRole` gained the PAX
  fields; `apply` seeds `useSetupStore` (so a guest's disabled panel and badge agree), PUT/PATCH
  send them from the host, `rebase` keeps a just-clicked switch.
- `frontend/src/domains/setup/steps/Step_Players.tsx` — guests render `PaxBadge` from the draft's
  choice instead of hiding it.
- `frontend/src/domains/setup/steps/Step_Players.test.tsx` — guest sees the badge with draft
  `pax: true`; official lobby shows none.
- `frontend/src/domains/network/setupSync.test.ts`, `setupSyncRace.test.tsx` — role/snapshot
  fixtures carry the new fields.

### QA (run this session)

- `uv run pytest -q tests/test_actor_guard.py tests/test_lobby_discovery.py tests/test_network_game.py` — 399 passed.
- `uv run pytest -q tests/test_tickets.py` — 3 passed.
- `uv run ruff check src tests` — no issues.
- `uv run mypy src tests` — no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/network/setupSync.ts src/domains/network/setupSync.test.ts src/domains/network/setupSyncRace.test.tsx src/domains/setup/steps/Step_Players.tsx src/domains/setup/steps/Step_Players.test.tsx` — no issues.
- `npx vitest --run src/domains/setup` — 57 passed; also `npx vitest --run src/domains/network/setupSync.test.ts src/domains/network/setupSyncRace.test.tsx src/domains/setup` — 61 passed.

### Skipped

- Full `pytest`/`tests/engine` — out of scope for this change and slow.

### Notes / open questions

- **Server restart needed**: the draft shape gained fields (`pax`, `paxShardCopies`); a running
  backend must be restarted for lobby clients to receive them.
- Drafts saved before T-0084 have no PAX keys; the frontend treats them as the official set until
  the host re-saves (next PUT/PATCH writes the fields). No unsourced rule was needed.
