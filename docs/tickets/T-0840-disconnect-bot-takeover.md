---
id: T-0840
title: A player disconnected for 2 minutes is covered by a bot; the seat returns to the player at once on reconnect
status: open
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

When a player's connection drops (closed laptop, lost Wi-Fi), the game does not wait forever: after 2 minutes a
bot plays their seat. The moment they come back, the seat is theirs again. Everyone sees both events in the
Activity feed. If they never come back, the bot finishes the game for them.

## Context

- Plan: `docs/plans/online-beta.md` (Solution row Disconnect, Testing seams "Hand-over"). User decisions
  2026-12-21: grace **2 minutes**; hand back **at once**; a never-returning player's seat is finished by the bot and
  recorded as "bot (for <nick>)" (history: T-0841).
- Depends on T-0834 (per-table context, one `BotRunner` per table) and T-0835 (account <-> seat link).
  Also after T-0821 and T-0823 (they own `src/core/activity.py` and the Activity renderer).
- Bot seats today: `PlayerState.control_type` + `bot_autonomy`; `src/core/bot_seat.py` is the one place that
  decides "may the engine decide for this seat" (`engine_decides`, `autonomous`, `human_seat_count`). A covered
  seat must be an **autonomous** bot (answers like a person through the same routes, RULES 65.9), so
  `BotRunner` (`src/api/bot_runner.py:176-179` picks BOT seats) plays it with no new code path.
- Rules (house rules, our engine): `docs/rules/R65.md` (bot seats, 65.9) needs a new entry for "covered seat"
  before code. ⚠️ ASSUMPTION (asked to the user 2026-12-21, record the answer in R65): while covered, the seat counts
  as a **bot** for `human_seat_count` (RULES 54.13 bluff auto-pass) and for AFK strikes (54.12 e).
- Presence today: `ConnectionManager.disconnect` only drops the socket (`src/api/connection_manager.py:67-69`); no
  per-seat online status. `src/api/presence.py` is the pointer relay (R44) - unrelated, do not mix.
- Timing: no server timers exist; deadlines are settled lazily under the game lock (`settle_due`,
  `src/api/app.py:485-491`) with `ctx.service.now()`; the bot runner loop ticks too. Use the same: record
  `disconnected_at` per seat, settle "2 minutes passed" on the next tick / request. Injected clock only.
- No double move across the switch: the bot's move and the returning human's move race - reuse the stale-seq
  refusal (`X-Expected-Seq`, T-0813, `bot_runner.py`).
- The switch is a state change, so it goes through `StateService` (commit + broadcast) and reaches the Activity feed:
  `src/core/activity.py` + `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` +
  `tests/test_activity.py` (guard `tests/test_activity_contract.py`).
- Human seats in a local (non-public) game: same behaviour only when network mode is on; solo games never switch.

## Steps

1. `docs/rules/R65.md` - "covered seat" entry: grace 2 min, autonomous bot, hand back at once, counts as bot for
   54.13 / 54.12 e (per the user's answer), source = user decision 2026-12-21.
2. `src/core/bot_seat.py` - `cover_seat(state, pid)` / `uncover_seat(state, pid)` (MUTATE a copy like the other core
   helpers): store the original control type, set BOT + autonomy, and back.
3. `+src/api/seat_takeover.py` - per-table seat connection tracking (from the WebSocket identity), `disconnected_at`,
   settle on tick: cover after 2 min, uncover on the first authenticated connection of that seat.
4. `src/api/connection_manager.py`, `src/api/app.py` (WebSocket connect / disconnect hooks), `src/api/bot_runner.py`
   (tick settles takeovers) - wiring.
5. `src/core/activity.py`, `describeActivity.tsx` - `seat_covered_by_bot` / `seat_returned` facts and headlines.
6. `+tests/test_seat_takeover.py` - disconnect -> 1:59 no change -> 2:00 covered -> bot moves -> reconnect ->
   human at once; a reconnect at 1:59 cancels; no double move when the human acts while the bot submits; solo game
   never switches. `tests/test_activity.py` + the describeActivity test - the two new facts.

## Done when

- Observable behaviour: a dropped player's seat is played by a bot after 2 minutes and returned on reconnect;
  the feed says so.
- Test: `tests/test_seat_takeover.py`, `tests/test_activity.py` pass.
- Guard: `tests/test_activity_contract.py`, `tests/engine/test_bot_runner.py`, the bot-seat tests stay green.

## QA

```bash
uv run pytest -q tests/test_seat_takeover.py tests/test_activity.py tests/test_activity_contract.py tests/engine/test_bot_runner.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/core/bot_seat.py src/api/seat_takeover.py src/api/connection_manager.py src/api/app.py src/api/bot_runner.py src/core/activity.py tests/test_seat_takeover.py
uv run mypy src/core/bot_seat.py src/api/seat_takeover.py src/api/connection_manager.py src/api/app.py src/api/bot_runner.py src/core/activity.py tests/test_seat_takeover.py
cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- History rows for covered seats (T-0841).
- A "your turn" sound / tab notification (backlog).
