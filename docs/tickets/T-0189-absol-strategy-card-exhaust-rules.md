---
id: T-0189
title: Absol agenda rules - exhausted strategy cards in the pool, all-abstain and missing-voter outcomes
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game, a strategy card exhausted by an agenda behaves as the Absol rules say: its trade goods go back to the
supply, it can still be picked for its initiative (no strategic action while exhausted), an exhausted unchosen card
gets no trade good, and every exhausted pool card readies in the status phase. When everyone abstains the speaker
counts as the top voter, and an action owed by voters of an outcome nobody voted for is done by the speaker.

## Context

- Rulings (in force): `docs/rules_pax/R_absol_rules.md` — 8.23, 81.6a, 84.1d, 84.2b, 8.14c, 8.18b (all `[A]`,
  source `docs/rules_pax/SOURCE_absol_faq.md`).
- Gaps found in T-0185 "### Absol FAQ pass":
  - 8.23 — `src/core/exhaust.py:79-103` never returns the card's trade goods (`strategy_card_tg` only in
    `src/core/strategy_phase.py:354-355`, `:450-468`).
  - 81.6a — per-player exhaustion only `src/core/exhaust.py:79-116`; status readies own cards
    `src/core/status_phase.py:457-463`.
  - 84.1d — a pool card has no exhausted state `src/core/exhaust.py:94-103`; check `src/core/strategic_action.py:397`.
  - 84.2b — `src/core/strategy_phase.py:446-452` adds a trade good to every unchosen card.
  - 8.14c — speaker decides but is not recorded as the top voter; `deemed_top_voter` is card-only
    `src/core/agenda_phase.py:1577-1596`.
  - 8.18b — hooks skip when nobody voted for the other outcome `src/core/hooks/agendas_pax.py:184-186`, `:200-202`.
- These are Absol rules: active only in a PAX game (content set), official games unchanged (test both).
- **Precondition:** the five pending PAX tickets are committed (agenda files carry their hunks).

## Steps

1. Exhausted state for pool strategy cards in one central place (`exhaust.py`), trade goods returned on exhaust,
   picking allowed, strategic action refused while exhausted, no trade good placed, readied in status step 6.
2. 8.14c: all abstain ⇒ the speaker is the recorded top voter of the resolved outcome (central, not per card).
3. 8.18b: central fallback — when an outcome needs an action from voters of the other outcome and there are none,
   the speaker performs it; remove the per-card skips.
4. Tests: `tests/test_pax_agendas_*.py` / `tests/test_strategy_phase.py` for each rule, PAX and official; Activity
   feed lines; web-data shows an exhausted pool card.

## Done when

- Each rule above has a PAX test and the official behaviour is unchanged (test).

## QA

```bash
uv run pytest -q tests/test_strategy_phase.py tests/test_status_phase.py tests/test_pax_agendas_0.py tests/test_activity.py
uv run ruff check src/core
uv run mypy src/core/exhaust.py src/core/strategy_phase.py src/core/status_phase.py src/core/agenda_phase.py src/core/strategic_action.py
```

## Out of scope

- Frontend look of an exhausted pool card (later, session A), `docs/rules_pax/**`.

## Result

status: done. All six Absol points implemented centrally; official games untouched (tests pair PAX with
official).

### Changed files

- `src/core/game_state.py` - new `GameState.exhausted_pool_strategy_cards` (initiative list, default empty).
- `src/core/exhaust.py` - the ONE home of strategy-card exhaustion: `pax_rules_active` (content-set gate,
  module-level `variants` import, `:91`), `_return_card_trade_goods` (8.23), `exhaust_pool_strategy_card`
  (`:142`), `pool_strategy_card_exhausted` (`:137`), `take_pool_strategy_card` (`:151`),
  `return_strategy_card_to_pool` (`:165`), `ready_all_pool_strategy_cards` (`:183`);
  `exhaust_strategy_card` (`:79`) returns the card's TG first in a PAX game;
  `exhaust_strategy_card_by_initiative` (`:119`) also exhausts a pool card. Its docstring no longer claims
  official games cannot have an exhausted pool card: an eliminated player's cards return there whether
  exhausted or not (`docs/rules_tirules/R_elimination.md:19`), so the marker is only written by the PAX rule.
- `src/core/strategy_phase.py` - pick carries the exhausted marker to the holder (84.1d, `:319`), Public
  Disgrace undo returns it to the pool (`:381`), `accumulate_unpicked_tg` skips an exhausted unchosen card
  (84.2b, `:458`). `reset_strategy_cards` (`:516`) no longer touches the pool marker: readying is status
  step 6 only, so `close_round_cards` / `POST /round/next` cannot ready a card the agenda just exhausted.
- `src/core/status_phase.py` - status step 6 readies the pool cards (81.6a, `:465`).
- `src/core/agenda_phase.py` - `_resolve` records the speaker as `deemed_top_voter` of the resolved outcome
  when nobody voted for it (8.14c, `:1091`; a card's own deemed record, Committee Formation, wins).
- `src/core/agenda_tally.py` - `top_voter` names the speaker for an outcome nobody voted for while its agenda
  is resolved (8.18b, `:231`); "other top voter" reads keep their answer.
- `src/core/activity.py` - one fact when a strategy card in the common play area is exhausted
  (`strategy_card_exhausted`, value = initiative, `detail = "trade_goods"` when 8.23 returned its trade
  goods, `:869`) and one when it readies (`strategy_card_readied`, `:877`).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` (the actual path; the review
  wrote `frontend/src/domains/ActivityPanel/`) - renders both facts with `strategyCardName` ("exhausted
  Politics (its trade goods returned to the supply)", "readied Politics") plus the `UPDATE_VERB` headlines.
- `src/api/web_data.py` - `played` keeps meaning "the owner played it" (`owner_exhausted`), `exhausted` covers
  the pool too (`owner_exhausted or pool_exhausted`); docstring states the semantics.
- `src/api/routers/strategy.py` - `/strategy/cards` reports the pool exhausted flag.
- `docs/rules_pax/C_agendas.md` - removed the three `## Implementation gaps` bullets this ticket fixes.
- Tests: `tests/test_strategy_phase.py`, `tests/test_status_phase.py`, `tests/test_pax_agendas_0.py`,
  `tests/test_pax_agendas_1.py` (includes the end-to-end API scenario), `tests/test_activity.py` (appended),
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.strategyCards.test.tsx`.

### QA

```text
uv run pytest -q tests/test_strategy_phase.py tests/test_status_phase.py tests/test_pax_agendas_0.py tests/test_activity.py
181 passed
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/test_pax_agendas_4.py tests/test_agenda_tally.py tests/test_agenda_phase.py tests/test_agenda_effects.py tests/test_web_data.py tests/test_flows_agenda.py
298 passed
uv run pytest -q tests/test_game_state.py tests/test_turn_flow.py tests/test_skip_flow.py tests/test_save_migrations.py tests/test_save_resume.py tests/test_strategic_action.py tests/test_strategic_action_steps.py tests/test_strategic_action_api.py tests/test_reactions_misc.py tests/test_triggers.py tests/test_hold_rewind.py tests/factions/test_nomad.py tests/factions/test_rulings_hacan.py
280 passed
uv run ruff check src/core src/api/web_data.py src/api/routers/strategy.py tests/test_strategy_phase.py tests/test_status_phase.py tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/test_activity.py
No issues found
uv run mypy src/core/exhaust.py src/core/strategy_phase.py src/core/status_phase.py src/core/agenda_phase.py src/core/strategic_action.py src/core/agenda_tally.py src/core/activity.py src/core/game_state.py src/api/web_data.py src/api/routers/strategy.py tests/test_strategy_phase.py tests/test_status_phase.py tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py
No issues found
cd frontend && npx tsc --noEmit -p tsconfig.app.json
clean
cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel
66 passed (23 files)
cd frontend && npx eslint src/domains/game-shell/components/ActivityPanel/describeActivity.tsx src/domains/game-shell/components/ActivityPanel/describeActivity.strategyCards.test.tsx
clean
```

Note: at the last run `uv run ruff check src/core` alone was red on `src/core/hooks/action_cards_economy.py:446`
(E501) - a file another lane is editing in parallel (out of lane A). Every file this ticket touches passes
ruff; the line above is the per-file run. `tests/test_activity.py` is append-only; mypy reports one
pre-existing `content_set` assignment at `tests/test_activity.py:1482` (not this ticket's code), so that file
is not in the mypy list.
Also green: `tests/test_rules_content.py`, `tests/test_tickets.py`, `tests/test_ruling_coverage.py`,
`tests/test_pax_literal_guard.py`.

### Anti-vacuity

Each changed production line was temporarily disabled, the affected test re-run (failing assertion below), then
restored and re-run green. Final green runs: `181 passed` (ticket QA), `298 passed` (PAX agenda/strategy/web-data
group), `66 passed` (ActivityPanel vitest).

1. Activity facts (`src/core/activity.py`): both pool-card loops suppressed.
   - `tests/test_activity.py:1818` `assert entry is not None` -> `assert None is not None` (no other fact for
     `agenda:confirm`).
   - `tests/test_activity.py:1835` `assert ("strategy_card_readied", None, "3", None) in facts` -> the fact set
     was empty.
2. Frontend cases (`describeActivity.tsx`): both case labels temporarily renamed.
   - `describeActivity.strategyCards.test.tsx:46` - the "exhausted / returned to the supply" text was not found
     (fact list empty).
   - `describeActivity.strategyCards.test.tsx:54` `expect(facts).toHaveLength(1)` -> `expected [] to have a
     length of 1 but got +0`.
3. 84.1d pick carries the marker (end-to-end test): `exhaust.take_pool_strategy_card` call disabled.
   - `tests/test_pax_agendas_1.py:493` `assert resp.status_code == 422` -> `assert 200 == 422` (`/strategy/play`
     accepted the card that should be exhausted).
4. 84.2b through the real round-end path: the skip in `accumulate_unpicked_tg` disabled.
   - `tests/test_strategy_phase.py:464` `assert closed.strategy_card_tg.get(7, 0) == 0` -> `assert 1 == 0`.
5. 81.6a status step 6: `exhaust.ready_all_pool_strategy_cards` call disabled.
   - `tests/test_status_phase.py:299` `assert not exhaust.pool_strategy_card_exhausted(state, 7)` ->
     `assert not True`.
6. Reset no longer readies the pool (item 2): `new_state.exhausted_pool_strategy_cards = []` temporarily
   re-added to `reset_strategy_cards`.
   - `tests/test_strategy_phase.py:466` `assert closed.exhausted_pool_strategy_cards == [7]` -> `assert [] == [7]`.
7. web-data `played`/`exhausted` split: `played` temporarily fed the combined flag.
   - `tests/test_pax_agendas_1.py:412` `assert politics["played"] is False` -> `assert True is False`.
8. 8.23 TG return + pool exhaust and the Public Disgrace undo (code unchanged since the first pass of this
   ticket; verified there), and 8.14c deemed / 8.18b fallback re-verified now after the concurrent
   `agenda_tally.py` edit: `tests/test_strategy_phase.py:412` `assert state.exhausted_pool_strategy_cards ==
   [3]` -> `assert [] == [3]`; `tests/test_pax_agendas_1.py:369` `assert run.after.strategy_card_tg[3] == 0` ->
   `assert 2 == 0`; `tests/test_strategy_phase.py:480` (undo) -> `assert [] == [3]`;
   `tests/test_pax_agendas_0.py:747` `assert {} == {"against": "p2"}` and `:787` `assert [] == ["grn_an"]`;
   `tests/test_pax_agendas_0.py:823` `assert None == "p2"`.

### Notes / interpretation

- 8.18b is implemented as one central read (`agenda_tally.top_voter`), not per card: a plain "most votes for
  <outcome>" query on a resolved agenda names the speaker when that outcome has no voters. "Other top voter" reads
  (`exclude=`) still return `None` (there is no such other voter) - but with 8.14c the all-abstain case now hands
  the speaker to them too, which is exactly what the cited `agendas_pax.py` guards used to skip; the Archived
  Secret test proves the note is given. No card keeps a PAX-specific "nobody voted" branch.
- 84.2b is covered twice: the public leaf (`accumulate_unpicked_tg`) and the real round-end path
  `close_round_cards` (what `POST /round/next` calls) with cards still held (status phase skipped / Political
  Stability keeps them), so the trade-good placement really runs and still skips the exhausted card.
- 81.6a: the status test now exhausts the pool card through `exhaust.exhaust_pool_strategy_card` (the call the
  Absol agenda outcomes make) and asserts that exact card is ready after step 6; the old player-card assertion is
  gone.
- End-to-end: `Flow` (real API, PAX registry) creates a game, runs the normal status -> agenda phase, votes
  Clandestine Operations "Against" (Politics exhausted in the pool), resolves the second agenda, `POST
  /round/next`, picks the exhausted card, `POST /phase/next`, then `POST /strategy/play` -> 422 "already played
  this round". The card's fleet-excess window is cleared through the same endpoint a player uses. This replaced
  the old test that forged `Phase.ACTION` by hand.
- The activity fact has no player (a pool card has no owner); the 8.23 part is `detail = "trade_goods"`.

### Skipped checks

- Full suite (`uv run pytest -q -n auto --dist worksteal`) and `tests/engine/**`: not run here - no engine file
  changed; the orchestrator owns the full gate. Targeted suites listed above cover every touched module.
- `uv run python -m src.audit.pax_coverage --write`: no card changed status (`coded` before and after).

### Open questions

- The ticket lists `docs/rules_pax/**` as out of scope while the harness asks for the `## Implementation gaps`
  update; the three fixed bullets were removed from `docs/rules_pax/C_agendas.md` (the file that actually holds
  them). Nothing else in `docs/rules_pax/**` was touched.
