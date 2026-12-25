---
id: T-0932
title: Online tables - a removed host loses the host's rights, a bot takes the seat of a removed player, and no passes leak
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

A host who is removed from a running game no longer controls it and no longer sees all cards; the next person at the table hosts. When a player is removed or blocked in a running game, a bot plays their seat, as after a lost connection,
so the game goes on. A solo or training game is not announced as an open network lobby. A spectator is not offered moves. While a Sabotage waits for an answer, nobody learns who passed before.

## Context

From the backlog (T-0895, T-0915, T-0920, T-0921, T-0927), read in the code on 2026-12-25, not reproduced. Line numbers are of `main` before T-0921 is merged: check them first. T-0921 already stops an admin from removing the host or a seated player of a
running game and ends the host rights of admins; the points below stay.

1. **A removed host.** `SeatRegistry.kick` (`src/api/seats.py:787`) and `post_lobby_kick` (`src/api/routers/network.py:653`) leave `host_account_id` and the host in the accounts database. `src/api/app.py:668-678` then gives the account `host=True`
   without a seat, and `Identity.sees_everything` (`seats.py:72`) sends the full state.
2. **A blocked host in a running game.** `_sever_at_table` (`src/api/routers/tables.py:555-568`) clears the host and names nobody ("No hand-over after the start"). `_handover` (`:433`) does this before the start and already skips blocked accounts.
3. **The seat of a removed player.** `SeatTakeover._kicked` (`src/api/seat_takeover.py:180`) takes such a seat out of the clocks and of the cover loop, so nobody plays it. `docs/rules/R65.md` 65.10 says so ("no cover, no return").
   **Changed by the director on 2026-12-25 and told to the user**: it is covered like the seat of a disconnected player; it is still not given back to the removed person. Fix R65.10 first.
4. **Spectator.** `frontend/src/hooks/useViewerSeat.ts:30-34` falls back to the first human seat, so `MapTile.tsx` offers "Activate system". The server refuses (403), so this is only the screen. Pattern: `useDeskPlayer.ts:50`. Other callers
   (`GameScreen/Seats.tsx:40` and more) use the seat only to turn the board and must keep that.
5. **Solo and training.** `StartScreen.tsx:97-140`, `trainingGame.ts:117-136` and `useLobbyRoom.ts:494` start the game and leave `seats.network` on (`network.py:431`); `POST /lobby/close` and `lobbyActions.close` (`useLobby.ts:161`) exist. The menu
   says "Network lobby open", the LAN list shows the game, and with `--no-bots` nobody can answer for a bot seat. Care: outside network mode web-data is not projected strictly, so simply closing the lobby may send the bots' hands to the browser.
6. **Passes.** `redact_reaction_windows` (`src/core/visibility.py:229`) filters `held_play.passed` but sends `held_play.counter.held_passed` (filled in `card_hold.py:627`) to everybody (RULES 54.11). Look at the other fields of the counter as well.
7. **Projection without players.** `visibility.py:112` and `:162` do not call `redact_reaction_windows`.
8. **Guard without a caller.** `src/core/player_fields.py:90` `assert_classification_complete` runs nowhere; `breakthrough_flipped` and `ground_ship_pool` are in no list (both are public today).
9. **Bug reports in parallel.** One report may have 16 MB (`REPORT_BODY_LIMIT`, `app.py:283`), but any number may arrive at once.
10. **Old docstrings.** `src/api/routers/game.py:138` and `src/api/web_data.py:267` say that a local game without a viewer is shown from the active player's side; it is the only person's side.

Guards: `tests/test_actor_guard.py`, `tests/test_activity.py`.

## Steps

1. `docs/rules/R65.md` 65.10 and `docs/rules/R44.md`: the new rule of point 3 and who hosts after the host is gone.
2. `src/api/seats.py`, `src/api/routers/{network,tables}.py`: removing or blocking the host of a running game hands the table over through the one `_handover`; without a successor nobody is host. A removed account has no host rights on any route.
3. `src/api/seat_takeover.py`: the seat of a removed player gets the usual grace and cover. It never returns to the old link; a person whom the host seats there again gets it back as today. `tests/test_seat_takeover.py::test_kicked_uncovered_seat_is_never_covered` states the old rule and changes.
4. `frontend/src/hooks/useViewerSeat.ts` or its callers: a spectator is offered no action. No change of the way the board is turned.
5. Solo and training: choose the smallest way that gives the behaviour in `## Done when`, and say in `## Result` why. A public server (`--public`) never leaves network mode.
6. `src/core/visibility.py`: points 6 and 7, tested on projections of every seat and of a spectator.
7. `src/core/player_fields.py`: sort in the two fields; one test calls the guard.
8. `src/api/routers/bug_report.py`: a small limit on reports handled at the same time, with a clear answer to the next one. Point 10 on the way.

## Done when

- The host of a running game is removed and, in a second case, blocked: the next person hosts, and the old account gets no hidden card from any route or socket.
- A removed and a blocked guest: after the grace a bot plays the seat, Activity says so, the old link stays dead.
- A solo and a training game after the start: not in the LAN list, the menu does not say that a lobby is open, a reload of the page finds the game, and the browser receives no more of the bots' cards than before this ticket. With `--no-bots` the person can answer for the bot seats.
- A spectator sees no "Activate system" on anybody's turn; a player does on their own.
- With a Sabotage waiting for Instinct Training, two players who passed and one who did not look the same to everybody else.
- `## Result` has the list of risk cases (`docs/tickets/README.md`, `### Wider checks`) and `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_seat_takeover.py tests/test_network_game.py tests/test_tables_api.py tests/test_visibility.py tests/test_card_hold.py tests/test_bug_report.py tests/test_actor_guard.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/domains/setup src/domains/map src/pages
npx vitest --run src/hooks src/domains/setup src/domains/map src/pages
npx playwright test e2e/solo-game.e2e.ts e2e/network-game.e2e.ts
```

## Out of scope

- The two-browser test of the online beta (T-0844), the look of the lobby, the limits of login and request size.
