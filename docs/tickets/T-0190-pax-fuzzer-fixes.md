---
id: T-0190
title: PAX fuzzer findings - Economic Equality cap, AFB deadlock, Checks and Balances VP source
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Three faults the PAX fuzzer found (T-0184) are gone: after Economic Equality "For" no player keeps more
commodities than the pinned value; a combat no longer freezes in the Anti-Fighter Barrage step; Checks and
Balances "Against" keeps a record of where the kept victory points came from.

## Context

- Evidence and analysis: `docs/tickets/T-0184-fuzzer-pax-content-set.md` "### Found problems" items 1, 2, 4
  (seeds, `fuzz_reports/pax/**/fuzz_*_seed*.json`, first `file:line`). Item 3 (Covert Legislation) is NOT here:
  it belongs to the "nothing manual" block (handoff).
- 1: `src/core/hooks/agendas_pax.py:306` `equality_for` never calls `economy.cap_commodities`
  (`src/core/economy.py:219-226`). Rule source: find the tirules ruling that a player returns commodities above a
  lowered commodity value (e.g. `docs/rules_tirules/C_relics.md#Dynamis Core`, `R_commodities.md`); cite it in the
  test. No source ⇒ `blocked`.
- 2: `src/engine/legal_tactical.py:1088` `_seat_with_afb_choice` treats a seat that already stored its AFB
  extra-dice pick as still choosing and withholds the other side's `BattleAfb` (bot generator; reachable via
  Plasma Scoring `technologies_pax.py:1606`). Check whether an official game can reach the same state (any AFB
  extra-dice source) and say so in `## Result`.
- 4: `src/core/hooks/agendas_pax_3.py:378` → `objectives.clear_public_scores` (`src/core/objectives.py:380-390`)
  deletes `objectives.scored` while the VP stay, without a `point_sources` row; mirror the Custodians-token ledger
  so VP provenance stays complete.
- Rulings report (2026-12-07): item 1 is backed by `R_commodities/rules-reference/2` (the commodity value is a
  maximum) and `C_relics/dynamis-core/1` (a lowered value returns the excess); R51 §51.7 now states the cap.
  Item 4: "Players do not gain or lose victory points as a result of this" is the card's own text
  (`assets/data/agendas/absol.json:63`), R51 §51.10. The card also returns every scored SECRET objective to the
  deck (`secret_objectives.return_scored_to_deck`, `src/core/secret_objectives.py:194-208`), which drops their
  provenance the same way - both halves need ledger rows. `clear_public_scores` returns only objective ids, so it
  must also report the scorers. Never call `objectives.award_points` for this (it adds VP; the fuzzer treats it as
  the only VP writer). Ledger shape (orchestrator decision, bookkeeping only): one `point_sources` row per
  player under the key `agendas:<checks and balances agenda id>`, value = public + secret VP kept; the
  assertion is on that row, not only on the total (`web_points` would reconcile any gap as `OTHER`).
- "The objective may be scored again" after the Against outcome (R51 §51.10, T-0125 decision) is unchanged
  here.
- **Precondition:** the five pending PAX tickets (T-0116, T-0119, T-0126, T-0130, T-0176) are committed - these
  files carry their hunks.

## Steps

1. Economic Equality "For": cap through the central `economy.cap_commodities`; test with sheet value 4.
2. AFB: a seat that already picked is not "still choosing"; regression test from the stalled seed state
   (`BotTable.inject` or a minimal state) - both sides get a legal action.
3. Checks and Balances "Against": cleared public scores AND returned scored secrets keep a VP source entry
   (shape in Context); test with one public and one secret scored: the ledger row equals both points,
   `victory_points` unchanged, and the fuzzer's `recomputed_vp` (`tests/engine/fuzz.py`) equals `victory_points`.
4. Replay the failing seeds: `uv run python -m tests.engine.fuzz --content pax --replay <seed> --scenario <s>` for
   mixed 9, 11, 16, 39, 42 and combat 14 - all OK; add them to `tests/engine/fuzz_seeds.json` with
   `"content": "pax"`.

## Done when

- The six seeds replay OK; new tests green; Activity feed covers any new visible effect.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_3.py tests/test_objectives.py tests/engine/test_fuzz_games.py tests/test_activity.py
uv run ruff check src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_3.py src/core/objectives.py src/engine/legal_tactical.py
uv run mypy src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_3.py src/core/objectives.py src/engine/legal_tactical.py
```

## Out of scope

- Covert Legislation (item 3), `frontend/**`, `docs/rules_pax/**`.

## Result

**Scope decision (orchestrator, review round):** T-0190 ships with seeds **9, 16, 39, 42** (all green).
`mixed 11` and `combat 14` move to the new ticket **T-0191 (Covert Legislation)** - after their fixed
fault they run into the out-of-scope Covert stall. The corpus and the fix tests below are green; the
review findings are addressed in `### Review fixes`.

### Changed files

- `src/core/hooks/agendas_pax.py` - `equality_for` now also calls the central
  `economy.cap_commodities` for every player after the forced TG return (the law is already recorded as
  "for", so `commodity_value` is the pinned 3). Docstring cites `R_commodities/rules-reference/2`,
  `C_relics/dynamis-core/1`, RULES.md 51.7.
- `src/engine/legal_tactical.py` - `_seat_with_afb_choice` returns False when the seat is in
  `ActiveCombat.afb_picks`: a seat that stored its pick is not "still choosing", so two seats with an
  extra-dice source no longer withhold each other's `BattleAfb`.
- `src/core/objectives.py` - `clear_public_scores` returns `{objective id: scorers}` (it used to return
  ids only); new `record_point_source` (the ledger write extracted from `award_points`, no VP change) and
  `objective_worth` (`points or 1`, the same rule as `web_points`/`recomputed_vp`).
- `src/core/hooks/agendas_pax_3.py` - Checks and Balances "Against" adds one `point_sources` row per player
  under `agendas:checks` = public + secret VP kept (bookkeeping only, VP untouched). A Firmament token
  (a scorer without a point) is skipped, so the ledger mirrors `recomputed_vp`.
- `tests/test_pax_agendas_0.py` - `test_economic_equality_returns_commodities_above_the_pinned_value`: sheet
  value 4, 4 commodities -> 3 after the "For", through reveal/vote/confirm.
- `tests/test_pax_agendas_3.py` - the case test now asserts the ledger row exists for both halves; new
  `..._keeps_the_vp_provenance` (1 public + 1 secret scored: ledger = both points, VP unchanged,
  `fuzz.recomputed_vp == victory_points`) and `..._does_not_ledger_a_plot_only_score`.
- `tests/engine/test_legal_windows.py` - `test_afb_both_sides_pick_and_still_get_a_legal_action`: two seats,
  Ambuscade each, both picks stored -> both get `battle_afb`; applying it leaves the AFB step. Confirmed
  the old predicate gives `{'p1': [], 'p2': []}` in that state.
- `tests/engine/fuzz_seeds.json` - PAX entries for mixed 9, 16, 39, 42 (`"content": "pax"`, 4 rounds).
- `docs/tickets/T-0190-pax-fuzzer-fixes.md` - status + this Result.

### Official game and the AFB deadlock (Context item 2)

Yes, official content can reach the same **state**: the extra-dice sources are the Argent commander
(Trrakan Aun Zulok, `combat.afb_extra_dice`) and the Strike Wing Ambuscade promissory note, so two seats
can both have one, both store a pick, and the other side's `BattleAfb` was withheld. PAX only makes it
common (Plasma Scoring registers the same point for any player with the technology - the stalled seed had
p2 letnev + p3 jolnar both on `technologies:ps`). The deadlock itself is generator-only: it hits a HUMAN
or autonomous-bot seat driven by `legal_actions` (the fuzzer drives "humans" the same way); a person
clicking the AFB step in the client is not blocked. The fix is in the shared generator, so official bot
games get it too.

### QA (all run in this session)

| command | result |
| --- | --- |
| `uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_3.py tests/test_objective_rulings.py tests/test_objective_progress.py tests/engine/test_fuzz_games.py tests/test_activity.py` | **247 passed** (4:15) |
| `uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py` | **13 passed** |
| `uv run pytest -q tests/engine/test_legal_windows.py tests/test_pax_gate_objectives.py tests/test_pax_objectives_public.py tests/test_pax_objectives_secret.py` | **200 passed** |
| `uv run pytest -q tests/test_web_points.py` (in the 236-passed run above) | passed |
| `uv run ruff check src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_3.py src/core/objectives.py src/core/secret_objectives.py src/engine/legal_tactical.py` | **clean** |
| `uv run mypy src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_3.py src/core/objectives.py src/core/secret_objectives.py src/engine/legal_tactical.py` | **clean** |

Seed replays (`uv run python -m tests.engine.fuzz --content pax --replay <seed> --scenario <s>`):

| seed / scenario | result |
| --- | --- |
| 9 mixed | **OK** (665 steps, 359 s) |
| 16 mixed | **OK** (599 steps, 246 s) |
| 39 mixed | **OK** (599 steps, 182 s) |
| 42 mixed | **OK** (347 steps, 65 s) |
| 11 mixed | **ERR** - `stalled: round 3 ... agenda_id='covert' kind='manual' outcomes=[] tied=[]` |
| 14 combat | **ERR** - `stalled: round 4 ... agenda_id='covert' kind='manual' outcomes=[] tied=[]` |

The two failures are T-0184 item 3 (`agenda_phase.covert_legislation_active(pax) == False`; the Absol
erratum opens as a manual agenda with no outcomes, so TIEBREAK has nothing to pick). Seed 11's typed-out
history shows `economic_equality` "For" resolved with the cap in force before the stall; seed 14 ran four
rounds past the old VP assertion.

### Skipped / not run

- `tests/test_objectives.py` (ticket QA) **does not exist**; ran the objectives test files above instead.
- `docs/PROGRESS.md` not edited (not in the ticket's files; the orchestrator owns the block entry).
- Frontend/`docs/rules_pax`/Covert untouched, per Out of scope.

### Open question (resolved)

Step 4's "all six seeds OK" cannot be met without the Covert Legislation fix (explicitly out of scope).
Orchestrator decision: ship with 9/16/39/42; `mixed 11` and `combat 14` go to **T-0191** (Covert
Legislation). No further action here.

### Review fixes

1. **MEDIUM AFB guard covers both sides** (`src/engine/legal_tactical.py`): `BattleAfb` is generated for
   nobody while ANY seat has an unpicked extra-dice choice of its own (it would resolve that seat's dice
   on the AUTO fallback). `_seat_with_afb_choice` also requires an AFB group - a source on a fleet with no
   AFB unit is not a choice (fuzz mixed seed 9). Once every such seat picked, both sides get `battle_afb`.
   Tests in `tests/engine/test_legal_windows.py`: both picked (both fire), A picked / B not (p1 `[]`, p2
   only `afb_extra_dice`), none picked (nobody fires), and source-without-AFB-unit (both fire).
2. **One "points or 1" rule**: `objectives.objective_worth` is now used by `objectives.py`
   (`score_public`, `score_secret`), `objective_events.py` (combat objective), `api/web_points.py` and
   `api/web_objectives.py`; the five copies are gone (behaviour unchanged).
3. **`checks_against` registry binding** (`src/core/hooks/agendas_pax_3.py`): the registry is read only
   after a public score or a scored secret actually disappeared; nothing cleared -> early return (the
   plot-token snapshot is taken first, so the Firmament exclusion still works).
4. **`api/web_points._scored_entries`** skips a plot-only scorer, matching `fuzz.recomputed_vp`; test
   `tests/test_web_points.py::test_breakdown_does_not_credit_a_plot_only_scorer`.
5. **Docs**: `ObjectivesState` comment (`src/core/game_state.py`) and `docs/bot/FUZZER.md` now name
   `objectives.record_point_source` as the bookkeeping-only ledger writer (no VP change).
6. **`docs/rules/R51.md` §51.10**: one line on the `agendas:checks` ledger (bookkeeping only).
7. **Corpus**: `uv run python -m tests.engine.fuzz --corpus --jobs 6` -> **10 games, 5498 steps, 0
   failed** (official 4/7/3/11/16/33 unchanged, PAX 9/16/39/42 OK).

Review-round QA (all run in this session): ruff clean and mypy clean on every changed source file (and on
the four changed test files); `tests/test_pax_agendas_0.py`, `test_pax_agendas_3.py`,
`test_objective_events.py`, `test_objective_progress.py`, `test_objective_rulings.py`,
`tests/engine/test_fuzz_games.py`, `test_activity.py`, `test_web_points.py` -> **280 passed**;
`tests/test_objective_rulings.py`, `test_pax_gate_objectives.py`, `test_pax_objectives_public.py`,
`test_pax_objectives_secret.py`, `test_web_data.py`, `tests/engine/test_legal_windows.py`,
`tests/engine/test_scoring_actions.py` -> **378 passed**; `tests/test_tickets.py` +
`tests/test_ruling_coverage.py` -> **13 passed**.
