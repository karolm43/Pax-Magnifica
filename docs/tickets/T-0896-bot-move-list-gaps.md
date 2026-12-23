---
id: T-0896
title: Let the bot see the sensible moves its list leaves out, and test greedy on obvious positions
status: open
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

The bot can spend one well chosen planet on a vote, move a large mixed fleet with a chosen cargo, retreat with a chosen token and cargo,
and follow a strategy card after Perfect Synthesis with empty reinforcements. Today these legal moves are missing from its list, so
no algorithm can pick them. Which moves are legal does not change: `src/core/` stays the referee. A small set of positions with one
obviously right move shows in minutes, without playing whole games, where `greedy` still plays badly.

## Context

- Source: code review of 2026-12-23; the director confirmed each point in the code, nothing was run. Contract: `docs/rules/R65.md`,
  `src/engine/CLAUDE.md` (no rule copied into `engine/`; a missing question gets a function in `core/`). The first candidate is always the
  safe default and keeps its place.
- **1. Votes** (`src/engine/legal.py:746-766`): all planets, or only the first one of the list. With planets worth 1, 4 and 4 the bot
  cannot spend a single 4.
- **2. Movement** (`src/engine/legal_tactical.py:902-935`): the list is cut to `_MAX_MOVE_VARIANTS` before `_can_move_group` checks it, and
  the cargo choices stand last. With five or more ship types they are never offered. Production already checks first and cuts later.
- **3. Retreat** (`legal_tactical.py:1328-1351`): always `pools[0]` of `retreat.token_pool_choices` (`src/core/retreat.py:343`) and always
  `retreat.default_cargo`.
- **4. Secondary after Perfect Synthesis** (`legal.py:419-420`, `legal_strategy.py:643-676`): with no token in the reinforcements the bot gets
  no "follow". Core takes a token from a chosen pool of the command sheet (`src/core/strategic_action.py:975-986`, rule 62.15). Core's own
  `_can_pay_secondary` (`:929-930`) says yes even when the sheet is empty too, so check that a player who must resolve the card is not left
  without any answer.
- **5. Production paid with commodities** (`legal_tactical.py:1103-1119`): offered only for a mandatory production with no other order. Core
  allows it only to a player with that permission (`spend_scope`, `payment.commodities_as_trade_goods`), so it matters to few players.
- Looked at and left alone: `_draw` in `src/engine/simulate.py:389-422` may deal a purged card, but only when a game would otherwise stop;
  that is written in the code on purpose.
- Every extra candidate costs thinking time. Keep the lists short and put the new variants where a cut does not remove them first.
- User decision 2026-12-23: no long bot games until `greedy` is checked and improved. The positions of step 7 are that check. Pattern:
  `tests/engine/test_greedy.py:172-215` (scores an available objective, takes a free planet next to home).
- Tests to follow: `tests/engine/test_legal_choices.py`, `tests/engine/test_legal_windows.py`, `tests/engine/test_legal_no_additional_votes.py`.

## Steps

1. `src/engine/legal.py`: votes also offer each single planet, within a small limit that keeps the most useful different values; laws and
   effects that limit votes work as today.
2. `src/engine/legal_tactical.py`: movement variants are checked first and cut afterwards, and cargo choices keep a place in the result.
3. `src/engine/legal_tactical.py`: retreat offers each token pool and one more cargo choice, if `core/` accepts it. Every offered retreat must
   pass the same check the route uses.
4. `src/core/strategic_action.py`: one public function that answers how this player can pay the open secondary, used by core itself and by
   `src/engine/legal.py` and `src/engine/legal_strategy.py` in place of the copy.
5. `src/engine/legal_tactical.py`: production orders that need commodities are offered beside the others when core allows that payment.
6. Tests for each point, in `tests/engine/test_legal_choices.py` and `tests/engine/test_legal_windows.py`; the core function in
   `tests/test_strategic_action.py` or the file that already covers the secondary.
7. `+tests/engine/test_greedy_positions.py`: 8 to 12 built positions, official content, each with one move or one mistake nobody would argue about.
   At least: score the objective that wins the game; take an undefended planet in reach; land troops after winning the space; do not attack
   a far stronger fleet; do not strip the home system next to an enemy fleet; do not exhaust more planets than a payment or a vote
   needs; use the last sensible action before passing. The live parameters of `greedy` with a fixed iteration limit, three seeds each.
   A position `greedy` fails is marked as an expected failure with one sentence why. Its choice is not changed here.

## Done when

- Planets worth 1, 4 and 4: a vote with exactly one 4 is on the list.
- A fleet of five ship types with fighters and ground forces: at least one legal cargo choice is on the list.
- Retreat with two possible token pools: both are on the list, and at least two different cargoes when the fleet carries something.
- Perfect Synthesis, empty reinforcements, tokens on the sheet: "follow" is on the list with each usable pool, and core accepts it. With an
  empty sheet too, the player can pass and the game goes on.
- A player with the commodity permission gets a production order that needs commodities; a player without it does not.
- Every move in the new tests is accepted by the engine when it is applied; the safe default is still first.
- Every position names its right move or its mistake; `## Result` has a table of position, seeds passed out of three and the reason of a
  failure, so that the director can write the ticket that improves `greedy`. The file runs in under two minutes.
- `## Result` has `### Anti-vacuity` for every point, and the number of candidates before and after for a large activation, a large move and a vote.

## QA

```bash
uv run pytest -q -n auto tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_legal_no_additional_votes.py tests/engine/test_legal_agenda_riders.py tests/engine/test_legal_cache.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_layer_guard.py
uv run pytest -q tests/test_retreat.py
uv run ruff check src/engine src/core/strategic_action.py tests/engine
uv run mypy src/engine src/core/strategic_action.py
```

## Out of scope

- How the bot chooses (order of candidates, evaluation, plans): `docs/plans/bot-architecture.md`, waits for the user's yes.
- `legal_social.py`, `legal_components.py`, `actions_*` (T-0890 to T-0892), `simulate.py`, `engine_config.json`.
- Arena and fuzz runs.
