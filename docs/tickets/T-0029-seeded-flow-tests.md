---
id: T-0029
title: Make the faction flow tests repeatable and close one card playability gap
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

The faction flow tests give the same result on every run, and no card is offered as playable when the
game then refuses it.

## Context

- `tests/factions/flow_harness.py` creates the game with `/game/new` WITHOUT a seed, so relic, agenda and
  action decks differ every run. Seen as random failures: `test_flows_naalu.py::
  test_iconoclast_gdy_rywal_kuje_relikt` ("It is now The Federation of Sol's turn to respond": the drawn
  relic asks its owner first) and one `test_flows_naaz` test.
- `NewGameRequest.seed` exists. Tests whose meaning depends on a drawn card must set that card on purpose.
- Playability gap from T-0028: the action card `distinguished` (Distinguished Councilor) is offered under
  the law Representative Government and refused by core. Rules: `docs/rules_tirules/C_action_cards.md`,
  `C_agendas.md`; code: `core/action_cards.playability`, `core/hooks/reactions_agenda.py`.

## Steps

1. `tests/factions/flow_harness.py` - pass a fixed seed. Fix each test that only passed with luck by setting
   the needed deck or hand explicitly, not by searching for a lucky seed.
2. `core` - the card is not playable when it cannot have an effect; same check in playability and in the
   effect. Add the test next to the existing ones for the card, with the ruling tag.

## Done when

- The whole `tests/factions` folder passes three times in a row, also with another seed set temporarily.

## QA

```bash
uv run pytest -q -n auto tests/factions
uv run pytest -q -n auto tests/factions
uv run pytest -q -n auto tests/factions
uv run pytest -q -n 4 tests -k "agenda or action_card" --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Frontend, bots, other cards (report them).

## Result

### Changed files

- `tests/factions/flow_harness.py` - `FLOW_SEED = 2026` passed to `/game/new` (map, speaker, all deck
  orders, secret deal); new `Flow.set_deck(deck, cards, key=None)` God-Mode helper that fixes a deck
  stack through `PUT /state` (and sets `relic_deck_seeded`), so a scenario names the drawn card
  instead of trusting the shuffle.
- `tests/factions/test_flows_naalu.py` - `test_iconoclast_gdy_rywal_kuje_relikt` sets
  `relic_deck = ["thetriad"]`: Book of Latvinia / The Obsidian ask the relic's owner first and the
  Iconoclast accept then failed with "It is now The Federation of Sol's turn to respond" (reproduced
  on seeds 6, 18, 37, 46, 60, 63, 68).
- `tests/factions/test_flows_naaz.py` - `test_perfect_synthesis_przez_api` sets the same plain relic:
  a "when you gain" decision of the drawn relic collided with the hero's window ("Another timing
  window is already open", reproduced on seeds 6 and 18).
- `src/core/hooks/reactions_agenda.py` - `_no_additional_votes` = `agenda_phase.single_vote`; used by
  `_distinguished_ok` (playability/reaction window) and by the `distinguished` effect, so
  Representative Government "For" (assets `pok.json`/`rep_govt`, R51 51.6) neither offers the card
  nor lets it resolve silently.
- `tests/test_reactions_agenda.py` - `test_distinguished_nie_pod_representative_government`
  (`@ruling("C_action_cards/distinguished-councilor/1", "R_agenda_phase/rules-reference/14")`):
  playability is false after the player's single vote and the effect raises.

### Follow-up: Bribery and the additional-vote audit

- `src/core/hooks/factions/hacan.py` - the same `agenda_phase.single_vote` gate in Gila the
  Silvertongue's window (`_commander_window`) and in `gila_the_silvertongue` before the trade goods
  are spent. Sources: the law text (`pok.json`/`rep_govt`: "Players cannot cast additional votes"),
  R62 149 ("Representative Government: no extra votes"), `F_hacan` Gila 1.
- `tests/factions/test_hacan.py` - `test_gila_no_extra_votes_under_representative_government`
  (`@ruling("R_agenda_phase/rules-reference/14")`): not playable, the effect raises and nothing is
  spent; available again without the law.
- `src/core/hooks/reactions_agenda.py` - Bribery: `_no_additional_votes` in `_bribery_ok` and a guard
  in `bribery` before spending. Sources: `assets/data/action_cards/action_cards.json` note "This card
  is useless ... if representative government is in place", the law text, R51 51.6; `C_agendas`
  Representative Government has no rulings.
- `tests/test_reactions_agenda.py` - `test_bribery_nie_pod_representative_government`
  (`@ruling("C_action_cards/bribery/4", "R_agenda_phase/rules-reference/14")`): not playable, the
  effect raises and all 4 trade goods stay.

Audit of every implemented way to cast ADDITIONAL votes in `src/core/hooks` (only two places write
votes: `agenda_phase.cast_vote` + `extra_votes`, and `agenda_phase.add_votes`):

| Source | Path | Under Representative Government |
| --- | --- | --- |
| Bribery (action card) | `add_votes` | playability gap - fixed here |
| Distinguished Councilor (action card) | `add_votes` | playability gap - fixed here |
| Hacan Gila the Silvertongue (commander) | `vote_modifier`, TG spent on use | gap (TG for no votes) - fixed here |
| Argent Zeal (faction ability) | `vote_modifier` | respected: `cast_vote` sets 1 vote, `extra_votes` skipped |
| Keleres Odlynn Archon (leader) | `vote_modifier` + prediction/payout | votes suppressed by `cast_vote`; the ability still predicts and pays out, so it is not a no-effect card - left unchanged |
| Predictive Intelligence (technology) | `cast_vote(use_predictive=True)` | respected: refused for a single vote |
| Empyrean Blood Pact (promissory note) | `add_votes` | respected: explicit `single_vote` guard |
| Relics | none adds votes | n/a |
| `agenda_phase.add_votes` | the central refusal (`single_vote`) | already the right central place for post-vote additions - kept |

### Follow-up 2: Keleres Odlynn Archon (user decision 2026-12-03)

- `src/core/hooks/factions/keleres.py` - `archon_inputs` drops the `votes` field while
  `agenda_phase.single_vote` holds; `operation_archon` treats the votes as 0, records the prediction,
  purges the card and keeps the payout. A stale request that still sends the removed `votes` field is
  accepted and counts as 0 (`offer_inputs.validate_params` ignores fields the form does not declare).
  Card text: the payout is "for each player that abstains or votes for another outcome" - per player,
  not per additional vote; the cost is "purge this card", so 0 votes changes neither.
  `archon_token_inputs` depends on the payout count, not on the votes, so it is untouched.
- `docs/rules/R62.md` - Odlynn Myrr entry: "✅ User decision (2026-12-03)".
- Tests: `tests/factions/test_keleres.py::test_operation_archon_bez_glosow_pod_representative_government`
  (no votes field, stale `votes: 3` accepted with 0 additional votes, prediction + payout work, form
  unchanged without the law) and
  `tests/factions/test_flows_keleres.py::test_operation_archon_bez_glosow_przez_api` (offer view has no
  votes field, stale `votes: 3` accepted with 0 votes, payout 2 for two abstentions). Frontend: no
  change needed - the form is rendered generically from `offer.inputs` (`DecisionFields.tsx` maps by
  `input.kind`) and `frontend/src` has no Archon- or votes-specific code (`grep keleresheroodlynn /
  Operation Archon`). No change to the central `triggers.accept_offer`.

### QA (all run in this session)

- `uv run pytest -q -n 4 tests/factions` x3 -> `1740 passed` (`241.61s`, `212.32s`, `144.97s`).
- `FLOW_SEED = 6` temporarily, `uv run pytest -q -n 4 tests/factions` -> `1740 passed in 107.04s`;
  `FLOW_SEED` restored to `2026`.
- `uv run pytest -q -n 4 tests -k "agenda or action_card" --ignore=tests/engine` ->
  `675 passed, 112 skipped in 40.83s`.
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy src tests` -> `Success: no issues found in 731 source files`
- Extra: `tests/test_tickets.py tests/test_reactions_agenda.py` -> `57 passed`;
  `tests/test_ruling_coverage.py` + the other `Flow` users (`test_flows_agenda.py`,
  `test_hand_limit.py`, `test_cooperative*.py`, `test_rulings_ac_meta_rules.py`,
  `test_rulings_r_abilities_coex.py`) -> `194 passed`.
- Seed probe (throwaway script, not committed): the two fixed tests fail on the seeds listed above
  before the fix and pass on seeds 1-25 after it.
- Follow-up pass: `uv run pytest -q -n 4 tests -k "agenda or action_card or vote or predictive"
  --ignore=tests/engine` -> `703 passed, 112 skipped in 37.38s`;
  `uv run pytest -q tests/test_ruling_coverage.py tests/test_central_points.py tests/test_tickets.py`
  -> `18 passed`; `ruff check` / `mypy` on the four changed files -> `All checks passed!` /
  `Success: no issues found in 4 source files`; `tests/test_reactions_agenda.py tests/factions/test_hacan.py`
  -> `65 passed`.
- Archon pass: `uv run pytest -q -n 4 tests/factions -k "keleres"` -> `88 passed in 25.85s`;
  `uv run pytest -q tests/test_triggers.py tests/test_ruling_coverage.py tests/test_tickets.py`
  -> `43 passed`; `ruff check` / `mypy` on `keleres.py`, `test_keleres.py`, `test_flows_keleres.py`
  (+ `triggers.py`, unchanged by this ticket) -> `All checks passed!` / `Success: no issues found in
  4 source files`.

Skipped: `-n auto` was replaced by `-n 4` on the orchestrator's instruction - the T-0040 builder ran
arena/fuzz sweeps on the same machine (`-n auto` stalled at node startup twice under that load).
The suite count is 1740 (not 1738) because a parallel ticket added two tests to `tests/factions`.

### Open questions

None.

