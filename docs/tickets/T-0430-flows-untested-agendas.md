---
id: T-0430
title: API flow scenarios for every untested agenda (official + PAX)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every agenda the release gate lists as "untested" (6 official, 14 PAX) is resolved once in a real agenda phase
through the API: revealed, voted, outcome resolved, and its lasting effect (law) or one-time effect (directive)
observed later in play where the text says so, with Activity entries.

## Context

- List: `uv run python -m src.audit.compliance_sweep` -> `## Untested` -> `### agendas` of both content sets.
  Official today: conscription (Regulated Conscription), incentive (Incentive Program), minister_antiquities,
  minister_sciences, rep_govt (Representative Government), unconventional (Unconventional Measures).
- Harness: `tests/factions/flow_harness.py` (`Flow`, `covers`); the agenda flow helpers used by existing
  scenarios (grep `agenda` in `tests/factions/test_flows_*.py` and `tests/test_agenda_phase*.py` for how a test
  stacks the agenda deck and drives `/agenda/*` routes). Key: `@covers("agendas:<id>")`.
- Rules: `docs/rules/R51.md`, `docs/rules_tirules/C_agendas.md`, `docs/rules_pax/C_agendas.md`; numbers from
  `assets/`. Laws must be shown working at the moment they matter (e.g. Regulated Conscription on the next
  production, Minister of Sciences on the next research, Representative Government on the next vote).
- Failures: strict xfail with reason, no `src/` change, list in `## Result`.

## Steps

1. `+tests/factions/test_flows_agendas.py` - one scenario per id (official + PAX), `@covers("agendas:<id>")`.
2. Re-run sweep and gate with `--write`; new counts in `## Result`.

## Done when

- `### agendas` gone from `## Untested` in both sets, or each leftover has a strict xfail listed in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_agendas.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions/test_flows_agendas.py
uv run mypy tests/factions/test_flows_agendas.py
```

## Out of scope

- `src/` changes; the Galactic Crisis Pact exclusivity conflict (separate decision).

## Result

Changed files:

- `tests/factions/test_flows_agendas.py` (new): 14 API flow scenarios, one per untested agenda id,
  each `@covers("agendas:<id>")`, revealed/voted/confirmed through `/agenda/*` and observing the
  effect (law at the moment it next matters, directive immediately):
  `conscription` (PAX: industrial TG + next production pays 2 TG for 2 infantry),
  `incentive` (stage I revealed), `minister_antiquities` (elected gains the deck's top relic),
  `minister_sciences` (Technology primary researches at 0 TG with all planets exhausted),
  `rep_govt` (next agenda: planet vote refused 422, empty-planets vote = exactly 1),
  `unconventional` (For voters draw 2), `classified` (PAX: elected secret public, owner-voter draws 2),
  `grant_reallocation` (PAX: free research + other top voter buys it),
  `absol_affirmation` (Against: Custodians scorer -1 VP, Imperial Mecatol point blocked),
  `absol_hyperlane` (For: propulsion-only research offer), `absol_limits` (For: speaker token locked
  out by Mutiny), `absol_pax` (For: +2 strategy tokens, Warfare exhausted), `absol_sites`
  (For: 2 TG for one attached planet), `absol_spending` (Against: others lose ceil(half) TG).
  No agenda misbehaved: no strict xfails, no `src/` change, no findings for the director.
- `tests/factions/test_flow_coverage.py` (neighbour, required by the ticket QA): the guard's
  "real component" set did not know agenda/deck keys, so every `@covers("agendas:...")` failed it
  (verified ids first: the 8 shared ids exist in both catalogs, `absol_*` are PAX-set only).
  The known set now also accepts any real catalog id of either content set (catalog categories
  plus the registry dictionaries for planets/technologies/units/leaders/abilities/breakthroughs,
  which have no catalog rows); a typo still fails. This also validates the parallel T-0429/T-0431/
  T-0432 covers (`planets:avernus|styx`, PAX technologies) that were red in the same guard during
  this run - the director may keep or narrow this hunk at commit time.

QA (all run in this session):

- `uv run pytest -q tests/factions/test_flows_agendas.py tests/factions/test_flow_coverage.py tests/test_activity.py` -> **155 passed**.
- `uv run pytest -q tests/factions/test_flow_coverage.py` alone -> 3 passed (guard green, incl. the absol_* ids).
- `uv run ruff check tests/factions/test_flows_agendas.py` -> All checks passed.
- `uv run mypy tests/factions/test_flows_agendas.py` -> Success, no issues.
- `uv run python -m src.audit.compliance_sweep --write` + `uv run python -m src.audit.gate --write`:
  `### agendas` is gone from `## Untested` in both content sets (official Untested 47 -> 31,
  PAX 69 -> 45 at sweep time; totals also reflect the parallel T-0429/T-0431/T-0432 files then in
  the tree). Per Block 73 the regenerated `docs/audit/**` files were restored with `git checkout`
  and left clean for the orchestrator's regeneration after commit; `git status docs/audit` is empty.

### Anti-vacuity

No production change exists to revert (`src/` untouched by scope), so the lasting-effect assertions
were flipped to wrong values, run red, then restored by editing this test file only:

- `test_regulated_conscription_pax_through_the_api`: expected TG `4` instead of `3` -> `assert 3 == 4` FAILED.
- `test_representative_government_one_vote_each_next_agenda`: expected votes `2` instead of `1` -> `assert 1 == 2` FAILED.
- `test_discretionary_spending_against_halves_trade_goods`: expected rival TG `3` instead of `2` -> `assert 2 == 3` FAILED.

Restored expectations pass again in the full QA run above (155 passed).

Skipped checks: none of the ticket QA. Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED rework (status stays `review`):

1. **Both content sets per shared id (BLOCKER).** Added the missing variant scenario for each of
   the 8 shared ids (same `@covers` key, asserting that variant's own `assets/` text):
   `conscription` official (no TG clause; industrial planet pays 0, production still 2 TG/2),
   `incentive` PAX (top For voter draws 2 instead of scoring), `minister_antiquities` PAX
   (card at election, relic instead of scoring via Incentive Program),
   `minister_sciences` official (Technology primary/Sec free at 0 TG),
   `rep_govt` PAX (top For voter takes speaker; next agenda votes = planets exhausted, 2 ≠ influence sum),
   `unconventional` PAX (Against voter gains 1 command token), `classified` official
   (secret goes public, owner recorded as prior scorer, no draw),
   `grant_reallocation` official (gains tech, pays 1 fleet token per prerequisite, no buy offer).
   All 8 pass against current `src/`; no strict xfails, no findings.
2. **Activity assertions (SHOULD_FIX).** All 8 named scenarios now assert the feed entry via a new
   `_assert_agenda_activity` helper; the two loose `in fact.values()` asserts (conscription,
   minister_sciences) use it too. Note the feed shape by kind (probed): directives emit
   `type == "agenda"`, laws emit `type == "law_enacted"`, both with `value == <id>` — the helper
   accepts exactly those two types with the id as value (the literal `type == "agenda"` shape
   alone fails every law, e.g. rep_govt/classified facts are `law_enacted`).
3. **Guard narrowed (NIT).** `test_flow_coverage.py` no longer accepts every catalog id: it adds
   only the `agendas`/`genericcards`/`relics` catalog keys of both content sets (generic deck
   categories, as for agendas) plus a named literal list of the specific planet/technology/unit
   ids covered by the parallel T-0431/T-0432 scenarios currently in the tree (their tickets own
   any further widening). `planet_offer_keys` keeps its offer-hook restriction.
4. **NITs.** `technology` import moved to module level; all agenda Activity asserts share the helper.

QA (this attempt, all run in-session):

- `uv run pytest -q tests/factions/test_flows_agendas.py tests/factions/test_flow_coverage.py` -> **25 passed** (22 scenarios + 3 guard tests).
- `uv run ruff check tests/factions/test_flows_agendas.py tests/factions/test_flow_coverage.py` -> All checks passed.
- `uv run mypy tests/factions/test_flows_agendas.py tests/factions/test_flow_coverage.py` -> Success, no issues.

Anti-vacuity (Attempt 2): flipped the new assertions - PAX rep_govt votes `2`->`5` (the influence
sum) FAILED `assert 2 == 5`; official grant fleet tokens `5 - prereqs`->`5` FAILED `assert 2 == 5`.
Restored by editing only the test file; full QA green again (25 passed).

`docs/audit/**` shows modified in `git status` from parallel builders in this tree; untouched here.
