---
id: T-0896
title: Let the bot see the sensible moves its list leaves out, and test greedy on obvious positions
status: done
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

## Result

Changed files (only this ticket's `Owns` row):

- `src/core/strategic_action.py` - new public `secondary_payment_options(state, player_id)`
  (plain pool / Scepter / token alternative / Perfect Synthesis sheet pools; `[]` = cannot pay);
  `_can_pay_secondary` delegates to it. The reinforcements branch no longer answers "can pay"
  unconditionally: with an empty sheet too, a must-resolve player may pass (no dead end).
- `src/engine/legal.py` - votes also offer one single planet per distinct influence value
  (largest first, cap 3 values); `_secondary_payable` copy deleted.
- `src/engine/legal_strategy.py` - `secondary_payloads` decorates card choices with the core
  payment options (incl. `{"token_pool": pool}` per usable sheet pool); no way to pay = no follow.
- `src/engine/legal_tactical.py` - movement variants validated first, capped after, with the
  cargo choices reserved slots; production orders payable only with commodities offered beside
  the ordinary ones (max 3 incl. the explicit-spend variant) when `economy.commodity_lender`
  allows it; retreat offers every token pool and one more cargo load, each validated through
  the route's own core path (`require_choices` + `perform_retreat` on a clone).
- Tests: `tests/engine/test_legal_choices.py` (vote singles, large-fleet cargo, Perfect
  Synthesis sheet pools + empty-sheet pass, commodity production), `tests/engine/test_legal_windows.py`
  (retreat pools + second cargo), `tests/test_strategic_action.py` (core payment options),
  `+tests/engine/test_greedy_positions.py` (10 positions, 5 expected failures).

Candidate counts before -> after (same built states, measured with a throwaway script):

- Vote (planets 1/4/6, 3 outcomes): 7 -> 13 candidates (singles for 6, 4 and 1 per outcome).
- Large activation (BotTable round 9, active player to act): 15 -> 15 (unchanged).
- Large move (carrier/cruiser/destroyer/dreadnought/flagship + fighters, infantry on planets):
  15 -> 15 total, 13 moves both times; composition changes: the fighter-only, ground-only and
  leave-one cargo moves are now on the list (the flagship-alone variant gives up its slot to the cap).

Greedy positions (live parameters, 200 iterations, seeds 0/1/2; file runs in ~26 s):

| Position | Seeds passed | Failure reason |
|---|---|---|
| Score the winning objective (9 VP + scoreable public) | 3/3 | - |
| Activate the free planet's system | 3/3 | - |
| Land all troops on the undefended planet (commit step) | 3/3 | - |
| Do not attack a far stronger fleet (pass) | 0/3 | Activates the enemy system: one carrier into three dreadnoughts; the short own continuation and evaluation do not price the forced space combat. |
| Do not strip the home system (movement step) | 0/3 | Moves the home carrier + infantry to the free planet; the enemy fleet beside the emptied home system never moves in its continuation. |
| Vote with exactly the deciding planet (single 6 over a cast 5) | 0/3 | Abstains: exhausted planets are charged but winning the agenda has no evaluation term. |
| Follow Diplomacy before passing (ready exhausted planets) | 3/3 | - |
| Research when research is free | 3/3 | - |
| Announce retreat with a doomed fighter vs three dreadnoughts | 0/3 | Stays and dies: one fighter is worth so little that saving it does not beat fighting on. |
| Use the space dock (production step, 10 TG) | 0/3 | Skips production (`tactical_next`): the spend is charged at full weight against a small fleet gain. |

### Anti-vacuity

Each production hunk was reverted by editing only that hunk, the new test run red, then the
hunk restored and run green again (green in the QA runs below):

1. Votes - singles reverted to `every_legal[:1]`: `assert values == {1, 4, 6}` failed with
   `{6} == {1, 4, 6}` (test_legal_choices.py). Restored.
2. Movement - cap before checking restored (`variants[:_MAX_MOVE_VARIANTS]`): "no
   ground-forces-only cargo for the whole fleet" (test_legal_choices.py). Restored.
3. Retreat - first pool only + no alternative cargo: `assert {a.token_pool for a in retreats}
   == {"tactic", "fleet"}` failed with `{'tactic'} == {'fleet', 'tactic'}`
   (test_legal_windows.py). Restored.
4. Secondary core - sheet-pool branch reverted to the old unconditional plain option:
   `assert secondary_payment_options(state, "p2") == []` failed with `[{}] == []` and the
   sheet-pool test failed too (test_strategic_action.py). Restored. Secondary engine -
   `token_pool` payments dropped in `legal_strategy`: `assert {"tactical", "strategic"} <= pools`
   failed with `<= set()` (test_legal_choices.py). Restored.
5. Production commodities - beside-others block disabled: "no production order that needs
   commodities was offered" (test_legal_choices.py). Restored.
6. Greedy positions - no production change exists to revert (ticket: greedy's choice is not
   changed here). Characterization check instead: the passing predicates are not met by the
   safe-default first candidates (turn_pass / invasion_next / the score-none, pass and
   tech-None forms), verified in the experiment run; the five failing positions are `xfail`
   with their red top choices recorded in the table above.

QA (all run in this session):

- `uv run pytest -q -n auto tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_legal_no_additional_votes.py tests/engine/test_legal_agenda_riders.py tests/engine/test_legal_cache.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_layer_guard.py`
  -> **177 passed, 5 xfailed** in 285 s (the 5 xfailed are the expected greedy failures above).
- `uv run pytest -q tests/test_strategic_action.py tests/test_retreat.py tests/engine/test_legal_no_additional_votes.py tests/engine/test_layer_guard.py`
  (ticket's `tests/test_retreat.py` command, run combined with the core secondary tests)
  -> **53 passed**.
- `uv run ruff check src/engine src/core/strategic_action.py tests/engine` -> all checks passed.
- `uv run mypy src/engine src/core/strategic_action.py` -> no issues (21 source files).

Skipped: none of the ticket's `## QA`. No arena/fuzz/full suite (out of scope).

Notes: backend restart needed for a live game to pick the change up (no new routes or state
fields). No files outside the `Owns` row were touched; no errors in other tickets' files were
seen. Greedy itself (`simulate.py`, choice order, evaluation) is untouched - the five failing
positions are for the director's follow-up ticket.

### Attempt 2

Point 1 (production commodities): the beside-others block now runs whenever
`economy.lendable_commodities(s, pid) > 0` - the one permission check (lender exists,
commodities held, and not a passive bot seat, RULES.md 62.25/65.9) - including when the
ordinary result is empty (commodities are the only payment). The mandatory-grant branch
below it is kept, deliberately: a passive seat has `lendable_commodities == 0`, but a
mandatory grant (Sling Relay) must always have an answer and the spend that opened the
grant already opted in. Tests: `test_production_paid_only_with_commodities_needs_the_permission`
(autonomous+permission offered; passive seat not offered; autonomous without lender not
offered) and `test_mandatory_production_grant_answered_for_a_passive_seat`.

Point 2 (retreat validation): the Ion Storm case is reachable - proven by
`test_retreat_through_an_ion_storm_system_stays_offered` (combat system holds an ALPHA
Ion Storm token plus its printed ALPHA wormhole; `choice_needed == "a"`, the only
destination is the wormhole-linked system). Core now has the read-only
`validate_retreat` (the validation half of `retreat_in_place`, extracted as
`_retreat_plan` in `src/core/retreat.py`): it raises only for destination/cargo/pool
refusals and never runs ships-moved effects, dice or the Ion Storm choice. The engine
checks `require_choices` + `validate_retreat` (no clone), and if everything were still
filtered the previous default is offered unchecked - a seat that must retreat never gets
an empty list. Known remaining limitation, unchanged: actually *applying* such a
retreat through the bot action still needs an `ion_storm_token` choice the action does
not carry (the HTTP route has the field; `actions_tactical`/`bot_http` do not), so the
runner would fall through to the next candidate there. Flagged for the orchestrator;
not added here (outside this ticket's files).

Point 3/4/5 (greedy positions): every position now first asserts the expected move is in
the legal list (`_require_legal`, via `pytest.fail` so an xfail cannot swallow a setup
error). The dock position puts the Space Dock back (the fixture overwrites the home
planet's units) and proves `tactical_produce` is offered; the retreat position uses a
cruiser (a Fighter I cannot leave at all) and proves announcing is offered. All five
expected failures are now `xfail(strict=True, raises=AssertionError)`. The vote (`p3`)
and "only `turn_pass`" expectations are left as they were for T-0899. Rerun verdicts:
unchanged counts (5 passed, 5 xfailed, ~37 s), corrected reasons below - the dock and
retreat reasons in Attempt 1 were wrong because those positions were impossible.

| Position | Seeds passed | Failure reason (corrected) |
|---|---|---|
| Score the winning objective | 3/3 | - |
| Activate the free planet's system | 3/3 | - |
| Land all troops on the undefended planet | 3/3 | - |
| Do not attack a far stronger fleet (pass) | 0/3 | Activates the enemy system: one carrier into three dreadnoughts; the short own continuation and evaluation do not price the forced space combat. |
| Do not strip the home system | 0/3 | Moves the home carrier + infantry to the free planet; the enemy fleet beside the emptied home system never moves in its continuation. |
| Vote with exactly the deciding planet | 0/3 | Abstains: exhausted planets are charged but winning the agenda has no evaluation term. |
| Follow Diplomacy before passing | 3/3 | - |
| Research when research is free | 3/3 | - |
| Announce retreat with a doomed cruiser vs three dreadnoughts | 0/3 | Stays and fights on although announcing is offered: saving one cruiser is worth so little in the evaluation (fleet term) that it does not beat fighting three dreadnoughts. |
| Use the space dock (produce orders offered) | 0/3 | Skips production (`tactical_next`) although produce orders are on the list: trade goods and exhausted planets are charged at full weight against a small fleet gain, so "next step" scores best. |

Point 6: the cargo fill (capacity arithmetic + loading order) moved to
`core/retreat.cargo_by_priority` beside `default_cargo`; the engine only names the
priority order.

Point 7: `_move_variants` checks the reserved cargo choices first, then the partial
moves until the list is full (same result, no checks spent on thrown-away moves);
retreat candidates no longer clone the state (read-only validation, point 2).

Point 8: `_votes` caps the total at 60 candidates (abstain included): over the cap it
keeps the abstain, every full vote and one single-planet vote per outcome, then fills
round-robin by spend - order unchanged under the cap.

Point 9: the unreachable token-alternative fallback in `legal_strategy` is removed; the
must_resolve + from_reinforcements tests (engine and core) now say in their docstrings
that no card creates that state today.

Point 10: `docs/rules/R65.md` (65.8) was NOT edited. Exact sentences for its owners
(T-0899/T-0840) to apply there:

> - agenda votes: abstain first (when allowed), then for every outcome the full vote, one
>   single-planet vote per distinct influence value (largest first, at most three values)
>   and the remaining spend forms (foreign secret planets, Predictive Intelligence,
>   Executive-Order trade goods); the whole list is capped at 60 candidates without
>   dropping the abstain, a full vote or one single-planet vote per outcome.
> - movement: … (append) the variants are validated before the cap and the cargo choices
>   are checked first and keep their slots, so a large mixed fleet still offers its cargo
>   choices.
> - production: … (append) orders payable only with commodities are offered beside the
>   ordinary ones (at most three, incl. the explicit-spend variant) whenever
>   `economy.lendable_commodities` allows the opt-in - also when commodities are the only
>   payment; a mandatory production grant keeps its commodities answer even for a passive
>   seat.
> - combat: … retreat target = every legal system, for each destination every
>   command-sheet token pool when there is a choice and the default cargo plus one more
>   load, each checked read-only through core (`require_choices` + `validate_retreat`);
>   a seat that must retreat never gets an empty list.
> - strategy-card secondaries: … (append) how the token can be paid comes from
>   `core.strategic_action.secondary_payment_options` (plain pool, Scepter, token
>   alternative, or a Perfect Synthesis command-sheet pool per usable pool); with no way
>   to pay, no "follow" is offered and a must-resolve player may pass.

### Anti-vacuity (Attempt 2)

1. Production - gating reverted to the Attempt-1 condition (`result and
   commodity_lender...`): `test_production_paid_only_with_commodities_needs_the_permission`
   failed with "commodities-only production was not offered to the permitted autonomous
   seat" (test_legal_choices.py:2147). Restored; green.
2. Retreat - validation reverted to whole-retreat `perform_retreat` with the never-empty
   fallback disabled: `test_retreat_through_an_ion_storm_system_stays_offered` failed with
   "the only retreat destination vanished behind the Ion Storm choice", `assert []`
   (test_legal_windows.py:1733) - the storm case is reachable and the old check emptied
   the list. Restored; green.
8. Votes - cap raised to 600 (never engages): `test_vote_candidates_stay_under_the_bound_with_many_outcomes`
   failed with `AssertionError: 65` on `assert len(candidates) <= 60`
   (test_legal_choices.py:2213). Restored; green.

Attempt-2 QA:

- `uv run pytest -q -n auto tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_legal_no_additional_votes.py tests/engine/test_legal_agenda_riders.py tests/engine/test_legal_cache.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_layer_guard.py`
  -> **181 passed, 5 xfailed** in 408 s (the 5 strict xfails are the greedy positions above).
- `uv run pytest -q tests/test_retreat.py tests/test_strategic_action.py` -> **46 passed**.
- `uv run ruff check src/engine src/core/strategic_action.py src/core/retreat.py tests/engine tests/test_strategic_action.py`
  -> all checks passed.
- `uv run mypy src/engine src/core/strategic_action.py src/core/retreat.py` -> no issues (22 files).

Skipped: none of the ticket's `## QA` (the retreat file ran combined with
`test_strategic_action.py`, as in Attempt 1). No arena/fuzz/full suite. `src/core/retreat.py`
was touched as instructed for point 2/6 (read-only check); its test file is green.
Backend restart still needed for a live game.

### Attempt 3

Point 1 (Ion Storm retreat applies): `BattleRetreat` gained
`ion_storm_token: bool | None = None` (`actions_tactical.py`, passed to
`battle.retreat_from_combat(..., ion_storm_token=...)` and as `"ionStormToken"` in
`bot_http.py`, like `TacticalMove`). `combat()` offers both values (`False` first) when
`ion_storm.choice_needed(...)` is not None, else `None`. The storm test now applies
EVERY offered retreat, and `test_battle_retreat_ion_storm_matches_http`
(`test_actions_parity.py`; `battle_retreat` moved from NOT_YET_COVERED to
TARGETED_KINDS) proves catalog action = HTTP body incl. `ionStormToken` (token flips
to BETA on both paths).

Point 2: the never-empty fallback is deleted. With the read-only check, an empty list
now means every destination was refused for cargo/pool/destination (or there is none) -
offering a just-refused move would not help.

Point 3 (human retreat unchanged): the named-pool check moved out of `_retreat_plan`
into `validate_retreat` only, so `retreat_in_place` refuses an empty named pool exactly
where it did before (at token placement, after rift losses). New core test
`test_retreat_lost_to_a_gravity_rift_with_an_empty_named_pool_succeeds`
(`tests/test_retreat.py`): the rift at the combat system destroys the retreating
cruiser, naming the empty "fleet" pool succeeds and places no token, while the
read-only `validate_retreat` (which does not roll the rift) refuses it.

Point 4 (positions cannot hide setup errors): `_check` raises the dedicated
`_GreedyMissedError` (an `AssertionError` subclass raised only there); all five xfails
are `raises=_GreedyMissedError`, so plain `assert` setup lines and `_require_legal`
failures surface as normal failures. `_require_legal` also applies the expected move
once on a copy - a move `core` refuses (e.g. announcing a retreat with nowhere to go)
fails the position as a setup error. Verdicts unchanged (5 passed, 5 xfailed, ~32 s).

Point 5: `validate_retreat` takes the `destinations` list `combat()` already computed
(no destination/KeyError re-search per candidate), and refusals are the dedicated
`RetreatRefusedError` (a `ValueError` subclass, raised by `_retreat_plan` and
`require_choices` for destination/cargo/pool only) - a plain `ValueError` from a hook
propagates out of `_retreat_valid` instead of being read as "refused".

Point 6: vote-cap `guaranteed` is deduped and built round by round (all full votes
before any single), and capped while building, so with many outcomes every outcome
keeps one vote before seconds are added.

Point 7: the mandatory-grant comment now gives the real reason (a mandatory grant must
have an answer; Sling Relay's input check runs without the opt-in and only picks
offerable systems).

Point 8: one shared `_voting_state` helper in `test_legal_choices.py` (with a
`p3_votes` option), used by both vote tests; the duplicated builder in
`test_greedy_positions.py` is gone.

### Anti-vacuity (Attempt 3)

1. Ion Storm HTTP - `"ionStormToken"` removed from the `bot_http` body:
   `test_battle_retreat_ion_storm_matches_http` failed with `table.check` reporting
   `battle_retreat: core OK, HTTP 422 {"detail": "This system has its own wormhole of
   the same type as the Ion Storm token - choose which wormhole your ships use."}`
   (test_actions_parity.py). Restored; green.
3. Rift/pool - the named-pool check temporarily put back into `_retreat_plan`:
   `test_retreat_lost_to_a_gravity_rift_with_an_empty_named_pool_succeeds` failed with
   "no seed where the rift destroys the retreating cruiser" (tests/test_retreat.py:484).
   Restored; green.

Attempt-3 QA:

- Ticket set: `uv run pytest -q -n auto tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_legal_no_additional_votes.py tests/engine/test_legal_agenda_riders.py tests/engine/test_legal_cache.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_layer_guard.py`
  -> **181 passed, 5 xfailed** in 362 s.
- `uv run pytest -q tests/engine/test_actions_parity.py tests/engine/test_route_coverage.py tests/engine/test_bot_runner.py tests/test_retreat.py tests/test_strategic_action.py`
  -> **83 passed** in 293 s.
- `uv run ruff check <touched files>` -> all checks passed.
- `uv run mypy src/engine/legal.py src/engine/legal_tactical.py src/engine/legal_strategy.py src/engine/actions_tactical.py src/core/strategic_action.py src/core/retreat.py src/api/bot_http.py`
  -> no issues (7 source files).

Skipped: none of the named checks. No arena/fuzz/full suite. Backend restart still
needed for a live game.

### Attempt 4 (Opus)

1. `src/core/retreat.py`: the late empty-pool refusal of `retreat_in_place` is now a
   `RetreatRefusedError`. Check and message have one home, `_require_pool_token`, used there and
   in `validate_retreat`. The order is unchanged (after the gravity rift). New test
   `test_surviving_ship_with_an_empty_named_pool_is_a_retreat_refusal` (`tests/test_retreat.py`):
   type and text on both paths, HTTP 422 with the same text.
2. The docstring of `RetreatRefusedError` lists the checks that raise it and the refusals that stay
   a plain `ValueError`. `battle.announce_retreat` is not changed.
3. The docstring of `validate_retreat` names the rift case in which it is stricter.
4. `src/engine/legal_tactical.py` `combat()`: each (cargo, pool) is validated once, then added for
   every storm value; same candidates in the same order (refactor, no new behaviour).
5. The exception for a mandatory production grant is stated in `docs/rules/R65.md` (65.9) and in
   the docstring of `economy.lendable_commodities`. The code supports it with two limits, both in
   the sentence: only when no ordinary order can be paid, and only with commodities a lender allows.

Open: `docs/rules/R62.md` 62.25 assumption (d) still says "bots never opt in". That is older than
seat autonomy (65.9) and was not in this round's list, so it is not changed.

### Anti-vacuity (Attempt 4)

1. Late refusal put back to a plain `ValueError`:
   `test_surviving_ship_with_an_empty_named_pool_is_a_retreat_refusal` failed with
   `ValueError: Your fleet pool has no command token.` (raised in `retreat_in_place`, not caught by
   `pytest.raises(RetreatRefusedError)`); the rift test stayed green. Restored; green.

Attempt-4 QA:

- `uv run pytest -q tests/test_retreat.py tests/engine/test_legal_windows.py tests/engine/test_legal_choices.py`
  -> **142 passed** in 291 s. After the anti-vacuity restore `tests/test_retreat.py` ran again.
- `uv run ruff check` and `uv run mypy` on `src/core/retreat.py src/core/economy.py
  src/engine/legal_tactical.py tests/test_retreat.py` -> clean.

Skipped: full suite, arena, fuzz (as instructed).

### Verification (orchestrator, 2026-12-24)

- Both reviews APPROVE after three rework rounds (two by the builder, the last one by Opus, night rule of `QUEUE.md`).
- QA: the `## QA` files plus `test_actions_parity.py`, `test_bot_runner.py`, `test_strategic_action.py` and `test_tickets.py`: 268 passed, 5 xfailed
  (the five known weaknesses of `greedy`, for T-0899); ruff and mypy clean on the touched areas. No arena, no fuzz, no whole bot games.
- `docs/rules/R62.md` 62.25 (d) corrected by the orchestrator: only a passive bot seat never opts in (65.9).
