---
id: T-0468
title: Per-game undo policy (Everyone / Host only / Off)
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The host chooses in the lobby who may take back moves. Everyone (default) keeps today's behaviour.
With Host only, the host's own seat may still undo its last step or move, and every other player gets a clear
"Undo is limited to the host in this game" refusal. With Off, no player may undo a step or a move. The host's
full history undo always stays available as a recovery tool.

## Context

- Rules: `docs/rules/R44.md:188-191` (player undo is a user decision, not a TI4 rule). T-0466 adds the
  policy line.
- Player own-step undo: `src/api/routers/player_undo.py:38-40` `POST /undo/mine` (`actor: ActorId`),
  status `GET /undo/mine` at `:23`. Core limits: `src/core/player_undo.py:3-14`.
- Active-player move undo: `src/api/routers/tactical.py:191-204` `/tactical/undo-move`
  (`require(state, actor, [state.active_player_id], "Undo move")`).
- Host full history: `src/api/routers/history.py:92` `/undo` (HostOnly). Not affected by the policy.
- How the host's seat is known: `src/api/seats.py:31-40` `Identity.host`. Find the player id the host plays.
- Depends on T-0467 (same `src/api/schemas/setup.py` and `src/core/new_game.py`).
- Guards: `tests/test_actor_guard.py` (no new mutating route), `tests/test_player_undo.py`,
  `tests/test_undo_move.py`.

## Steps

1. `src/core/game_state.py` — add `undo_policy: Literal["everyone", "host", "off"] = "everyone"` to the
   game state, with a default so older saves still load.
2. `src/api/schemas/setup.py` + `src/core/new_game.py` — `NewGameRequest.undo_policy` (same literal,
   default `"everyone"`) is copied into the state.
3. `src/core/player_undo.py` — one function `undo_allowed(state, player_id, is_host_seat) -> str | None`
   that returns the refusal reason or `None`. This is the single central point for the policy.
4. `src/api/routers/player_undo.py` and `src/api/routers/tactical.py` — call it. A refusal → `ValueError` →
   422 with the reason. `GET /undo/mine` reports `available: false` plus the reason, so the button hides or
   greys out.
5. `src/api/web_data.py` — expose `undoPolicy` next to `vpsToWin` (`:304`).
6. `tests/test_player_undo.py` and `tests/test_undo_move.py` — for each policy, a non-host seat and the host
   seat; `off` refuses both endpoints; host `/undo` still works under `off`.

## Done when

- `undo_policy="off"`: `/undo/mine` and `/tactical/undo-move` return 422 for every seat that reaches
  the policy check. (On `/tactical/undo-move` a non-active seat never reaches it: the pre-existing
  active-player `require` refuses it with 403 first.) `/undo` (host history) still works.
- `undo_policy="host"`: only the host's own seat passes.
- The default `everyone` changes nothing (existing tests green). An old save without the field loads.

## QA

```bash
uv run pytest -q tests/test_player_undo.py tests/test_undo_move.py tests/test_actor_guard.py tests/test_web_data.py
uv run ruff check src/core/player_undo.py src/core/game_state.py src/core/new_game.py src/api/routers/player_undo.py src/api/routers/tactical.py src/api/schemas/setup.py src/api/web_data.py
uv run mypy src/core/player_undo.py src/core/game_state.py src/core/new_game.py src/api/routers/player_undo.py src/api/routers/tactical.py src/api/schemas/setup.py src/api/web_data.py
```

## Out of scope

- `src/api/routers/history.py` (host history undo stays as it is).
- Frontend (the lobby control is T-0473; in-game buttons already read `GET /undo/mine`).
- Bots: `src/engine/` never calls undo.

## Result

Implemented the per-game undo policy (R44.7, user decision 2026-12-13):
`everyone` (default, unchanged behaviour) / `host` (only the host's own seat) / `off`
(no player undo; host full-history `/undo` untouched).

Changed files:

- `src/core/game_state.py` — `GameState.undo_policy: Literal["everyone", "host", "off"] = "everyone"`
  next to `vps_to_win`; the default keeps pre-field saves loading, and the field round-trips
  through `model_dump`/`model_validate` (save files) — covered by
  `test_domyslna_polityka_i_stary_zapis_bez_pola`.
- `src/core/player_undo.py` — `undo_allowed(state, player_id, is_host_seat) -> str | None`, the
  single central point: `off` → "Undo is turned off in this game", `host` + non-host seat →
  "Undo is limited to the host in this game", otherwise `None`.
- `src/api/schemas/setup.py` — `NewGameRequest.undo_policy` (same literal, default `everyone`).
- `src/core/new_game.py` — `NewGameOptions.undo_policy`, validated like `vps_to_win` and copied
  into the state in `create_game`.
- `src/api/routers/game.py` — one-line neighbour wiring `undo_policy=request.undo_policy`
  (same pattern as T-0467's `vps_to_win`/`speaker_index`; without it the request field would
  never reach `create_game`). Outside the ticket's `## Steps` file list, flagged here.
- `src/api/routers/player_undo.py` — `is_host_seat(ctx, request, player_id)`: the host identity
  seated as that player, or `player_id == ctx.seats.host_seat` (the canonical host-seat registry
  used by `network.py:_seats`). `GET /undo/mine` short-circuits to `available: false` + refusal
  reason; `POST /undo/mine` raises 422 with "You cannot undo: <reason>." after `merge_claimed`.
- `src/api/routers/tactical.py` — `/tactical/undo-move` calls the same central check (after the
  existing active-player `require`) and refuses with 422.
- `src/api/web_data.py` — `"undoPolicy"` next to `vpsToWin`.
- `tests/test_player_undo.py` — policy unit matrix, old-save default + round-trip, `off` refuses
  `GET`/`POST /undo/mine` while host `/undo` still rewinds, `host` passes only the host seat
  (both directions), `POST /game/new` forwards and validates the field.
- `tests/test_undo_move.py` — parametrized policy × host-seat matrix for `/tactical/undo-move`
  (`off` refuses even the host seat; `host` refuses non-host/no host seat; `everyone` ignores
  the host seat).

QA (all run in this session):

- `uv run pytest -q tests/test_player_undo.py tests/test_undo_move.py tests/test_new_game_factory.py tests/test_game_setup.py tests/test_web_data.py tests/test_actor_guard.py tests/test_save_resume.py tests/test_save_migrations.py`
  → **468 passed** (PowerShell does not expand `tests/test_save*.py`; the two save files were
  named explicitly).
- `uv run ruff check` on all changed files → no issues.
  `uv run mypy` on all changed files → no issues (10 files).
- No full suite, per instructions. No skipped checks within the named QA set.

### Anti-vacuity

Temporarily disabled the policy logic in `src/core/player_undo.py::undo_allowed` (edited only
my own hunk to `return None`, restored immediately after; no git commands used):

- Disabled run: `uv run pytest -q tests/test_player_undo.py tests/test_undo_move.py -k "undo_policy or undo_allowed or domyslna"`
  → **9 failed, 7 passed**. Failing assertion (representative):
  `tests/test_undo_move.py:112: AssertionError: assert 200 == 422` in
  `test_undo_move_respects_undo_policy[off-p1-422-turned off]` — with the policy disabled
  the undo succeeded instead of refusing. The `test_undo_policy_off_*`, both `host` tests in
  `test_player_undo.py`, and the `off`/`host` policy-unit cases failed likewise.
- Restored run: full named QA set green again (**468 passed**, ruff/mypy clean).

Open questions: none. Note for the reviewer: a host-operator without a seat (`host_seat=None`)
is not "the host's own seat" under `host` — it keeps `/undo` but not player undo; that follows
the ticket's "only the host's own seat passes" wording.

### Attempt 2

Reviewer fixes applied (2026-12-13):

1. **Local/trusted mode counts as host.** `is_host_seat` now returns `True` for a non-network
   identity when no host seat is registered (`host_seat is None`): the local user operates the
   server, so `undo_policy="host"` no longer refuses everyone in a solo/local game. Once a host
   seat IS registered (even locally), only that seat passes — the discriminating host-seat tests
   are unchanged. A network host-operator without a seat still is not a seat (keeps `/undo`).
   New test: `test_undo_policy_host_w_trybie_lokalnym_przepuszcza`; the tactical parametrize
   case `("host", None, ...)` flipped to 200 with that reasoning.
2. **`is_host_seat` moved** out of `src/api/routers/player_undo.py` into `src/api/actor.py`
   (signature `is_host_seat(request, *, host_seat, player_id)`); both `player_undo.py` and
   `tactical.py` import it from there.
3. **Old-save test through the real loader**: `test_domyslna_polityka_i_stary_zapis_bez_pola`
   now goes through `src/core/save_migrations.load_state` (version `None` for the pre-field
   snapshot, `CURRENT_SAVE_VERSION` for round-trips) instead of `GameState.model_validate`.
4. **Done-when wording**: the `off` bullet now notes that on `/tactical/undo-move` a non-active
   seat gets the pre-existing active-player 403 before ever reaching the policy check.

Changed in attempt 2: `src/api/actor.py`, `src/api/routers/player_undo.py`,
`src/api/routers/tactical.py`, `tests/test_player_undo.py`, `tests/test_undo_move.py`, this ticket.

QA (all run in this session):

- `uv run pytest -q tests/test_player_undo.py tests/test_undo_move.py tests/test_new_game_factory.py tests/test_game_setup.py tests/test_web_data.py tests/test_actor_guard.py tests/test_save_resume.py tests/test_save_migrations.py`
  → **471 passed**.
- `uv run ruff check` + `uv run mypy` on the changed files (`actor.py`, both routers, both
  test files) → clean.

#### Anti-vacuity (attempt 2)

Temporarily disabled only the new local-trusted branch in `src/api/actor.py::is_host_seat`
(edited my own hunk, restored immediately; no git commands):

- Disabled run: `uv run pytest -q tests/test_player_undo.py::test_undo_policy_host_w_trybie_lokalnym_przepuszcza "tests/test_undo_move.py::test_undo_move_respects_undo_policy[host-None-200-None]"`
  → **2 failed**: `assert 422 == 200` with detail "You cannot undo: Undo is limited to the host
  in this game." (both tests) — exactly the solo/local refusal the fix removes.
- Restored run: full named QA set green (**471 passed**, ruff/mypy clean).
