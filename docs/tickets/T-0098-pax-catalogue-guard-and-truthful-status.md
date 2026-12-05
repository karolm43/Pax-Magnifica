---
id: T-0098
title: Catalogue-wide PAX guard test and truthful coverage / UI status
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

One test fails whenever official logic can run under a replaced PAX card — through a hook, an effect, an inputs form,
a side registry, a core table or a handler — so the next E-Res / plot / `unlocks:`-style leak is caught before a
commit. The PAX coverage report and the "implemented" flag in the faction-component form tell the truth: a replaced
card counts as coded only through a PAX registration, never because an official entry exists.

## Context

- Depends on T-0095, T-0096, T-0097, T-0099 and T-0100 being in `review` or `done` (the guard must be green on the
  fixed tree). If one of them is not, implement the guard and list each remaining failure as an `xfail` with the ticket
  id that owns it — never as a silent skip.
- Source: `docs/rules/R67.md` §67.8 point 7 and the last bullet of §67.8 ("an uncoded card is marked as such, never
  silently played as the official one"); audit `docs/plans/pax-foundation-audit.md` §6 F6, F7 and §2 C1, T3.
  Pure infrastructure — no rulings report.
- Gate: `variants.official_active` / `entry_active` (T-0095). Registry of replaced keys: `registry.variant_replaced`
  from a live PAX registry (`StaticDataRegistry(content_set=variants.PAX)`, as the audit did — see audit §0 "Method").
- Status: `variants.pax_component_status` (`src/core/variants.py:782-809`), `rules_hooks.covered_components`
  (`src/core/rules_hooks.py:1105-1109`), `faction_components.form` "implemented" (`faction_components.py:396-397`),
  coverage report `src/audit/pax_coverage.py` → `docs/PAX_COVERAGE.md`, API `src/api/pax_status.py:23-38`.

## Steps

1. New `tests/test_pax_catalogue_guard.py`, parametrised over every key in the live PAX `variant_replaced`:
   1. every official hook whose (gate-normalised) component key is that key is not `variant_active`;
   2. `effect_for` / `inputs_for` / `ability_for` return `None` or a variant registration;
   3. every side registry gated in T-0095/T-0096/T-0097 (leaders unlock, faction_components, cooperative, promissory
      conditions/blockers, relic blockers/agent/on-lost/planets, agenda riders, exploration handlers, tech contexts,
      plot registry from T-0099) has no reachable official entry for the key;
   4. objective evaluator / threshold / spend / event tables (T-0100) have no live official entry for the key;
   5. `pax_component_status` returns `coded` only when 1-4 hold and a PAX registration exists (or the T-0092
      numbers-from-card-text rule applies).
   Expose the side registries through one small enumerable list (e.g. a `variants.GATED_REGISTRIES` or a function per
   module returning its keys) so a new registry added later must be listed — add a test that fails if a module
   registers id-keyed official entries that the guard does not enumerate, if that is feasible without heuristics;
   otherwise document the list in the test docstring.
2. `rules_hooks.covered_components` takes the registry (or a variant-aware sibling is added) and excludes official
   entries for replaced keys; `faction_components.form` uses it so a passive PAX leader/unit is not marked
   `implemented` because of its official hook.
   Known instance (T-0097 review): `declare_data_driven("explores:dmz")` (`src/core/hooks/frontier_cards.py:40`) and
   `declare_player_option("technologies:gls")` (`src/core/hooks/technologies_actions.py:53`) are not variant-aware, so
   `pax_component_status` reports `coded` for two components the gate makes inert. Declarations of this kind must count
   only for the official version (or take `variant=`).
3. Regenerate `docs/PAX_COVERAGE.md` with the existing command (`uv run python -m src.audit.pax_coverage --write`
   or whatever `src/audit/pax_coverage.py` documents) — never edit it by hand.

## Done when

- The guard passes on the tree (or every failure is an `xfail` naming its owner ticket).
- Deliberately re-enabling one official entry for a replaced key (local experiment, not committed) makes the guard fail
  — describe the experiment in `## Result`.
- `docs/PAX_COVERAGE.md` regenerated; counts explained in `## Result`.

## QA

```bash
uv run pytest -q tests/test_pax_catalogue_guard.py tests/test_variants.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Fixing a leak the guard finds in a module owned by another open ticket (mark `xfail` with that ticket id).
- PAX card effects. Frontend.

## Result

Status: review. One parametrised guard over every live PAX-replaced key (242), a variant-aware
`covered_components`, variant-aware official declarations, and a regenerated report. No leak was
found on the fixed tree, so there is no `xfail` and no failure owned by another ticket.

### Changed files

- `tests/test_pax_catalogue_guard.py` (new, 1218 tests):
  - per replaced key: no official hook is `variant_active`;
  - `effect_for` / `inputs_for` / `ability_for` return `None` or a variant registration;
  - no gated side registry serves an official entry (`GATED_REGISTRIES`, 19 entries: hooks,
    effects, inputs, abilities, declarations, leader unlocks, faction-component tables,
    cooperative pulls, promissory conditions/blockers, relic blockers/agent/on-lost/planets,
    agenda riders, Covert/Predictive Intelligence branches, exploration handlers, tech
    contexts, GLS, objective evaluator/threshold/payment/event gate);
  - objective `logic_for` is `None` or backed by a variant objective declaration;
  - `pax_component_status` is truthful both ways (`coded` iff a PAX registration exists and
    nothing leaks).
  - The list lives in the test on purpose: half the tables are module-private
    (`faction_components._BLOCKERS`, `relic_actions._AGENT_RELICS`, ...) and their modules are
    outside this ticket's files. `test_every_gate_caller_is_listed` scans `src/core/**` with
    `ast` for `variants.official_active|entry_active|active_entries` callers and fails if one
    is not enumerated, so a new gate user cannot slip in silently. A registry that never calls
    the gate cannot be detected without heuristics; the test docstring states that limit.
  - Known instances: `explores:dmz` / `technologies:gls` are not covered in PAX but are in an
    official game; a variant declaration counts only in PAX; a passive leader
    (`ghostcommander`) is `implemented=False` in PAX and `True` officially; a PAX hook makes it
    `True`.
- `src/core/rules_hooks.py`:
  - `_gate_key` is now public `gate_key` (the guard and `covered_components` need the same
    `unlocks:<leader>` -> `leaders:<leader>` mapping, not a second copy);
  - `declare_data_driven` / `declare_player_option` / `declare_core_rule` accept `variant=`;
    variant declarations live in `_VARIANT_DATA_DRIVEN` and `variant_registered` sees them;
  - `covered_components(registry=None)`: no argument keeps the historical official-only set;
    with a registry it keeps official hooks/effects/declarations only while their version is
    in play (`variants.official_active`) and adds the PAX hooks/effects/inputs/abilities/
    declarations of the version in play (`_variant_covered`). A replaced, uncoded component -
    including `explores:dmz` and `technologies:gls` - is no longer covered.
- `src/core/faction_components.py` - `form()` asks `covered_components(registry)`, so
  `implemented` describes the version in play (only line changed).
- `src/core/variants.py` - `pax_component_status` docstring states the rule; a non-replaced
  (own-id) PAX component is checked against `covered_components(registry)` so its variant
  registration counts. No status logic changed: the tree (after T-0097/T-0100) already
  reported `explores:dmz` / `technologies:gls` as `text-only`; the live lie was
  `covered_components()` / `form.implemented`.
- `docs/PAX_COVERAGE.md` - regenerated with `uv run python -m src.audit.pax_coverage --write`.
  The output is byte-identical to the committed report (deterministic generator): the status
  column was already truthful, so the fix shows up in `covered_components`, not in the table.

### Report counts (regenerated)

Unique cards 241: `coded` 12 (11 numbers-only public objectives through their variant
objective declaration + E-Res Siphons through its black_spectrum hook), `inherits-official` 0,
`text-only` 222, `official` 7 (relics kept from the official set, choice O). `text-only`
includes `explores:dmz` and `technologies:gls`, whose official declarations no longer count.

### Deliberately re-enabled official entry (local experiment, reverted)

Temporarily replaced the gate in `tech_effects._contexts_for` with `TECH_CONTEXTS.get(alias)`
(the official window table served unconditionally) and ran
`uv run pytest -q tests/test_pax_catalogue_guard.py -k "side_registries or no_replaced_key"`:
**23 failed, 220 passed** - 22 `technologies:<alias>` keys plus the aggregate
`test_no_replaced_key_leaks_anywhere`. Reverted the one-line change (`git diff` clean of the
experiment comment; full guard back to 1218 passed).

### QA (run in this session)

- `uv run pytest -q tests/test_pax_catalogue_guard.py tests/test_variants.py tests/test_pax_coverage.py`
  -> **1250 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  -> **7792 passed, 112 skipped**.
- `uv run ruff check src tests` -> **All checks passed!**
- `uv run mypy src tests` -> **Success: no issues found in 745 source files**.

Skipped: `tests/engine/` (excluded by the ticket QA; bot simulation untouched) and frontend QA
(backend-only ticket).

### Open questions

- The ticket's Known instance describes `pax_component_status` reporting `coded` for
  `explores:dmz` / `technologies:gls`. On this tree it already reports `text-only` (T-0100's
  status rewrite); the remaining lie was `covered_components()` / `form.implemented`, fixed
  here. Recorded so a reviewer does not look for a status-code change that no longer applies.
- The gated-registry list is test-local (private tables + modules outside this ticket's files).
  A future registry that is keyed by component id but never calls the gate is not detectable
  without heuristics; the `ast` gate-caller test catches every module that does call it.
- T-0099's Result mentions an `_official_plot` helper; the working tree gates the plot reveal
  hooks through `covers="genericcards:<id>"` instead (no `variants.official_active` call in
  `firmament.py`). Requirement 1 covers them and the guard finds no plot leak. Reported only
  as a documentation mismatch, not changed.

### Review round 2 (2026-12-05)

All eight findings addressed; every probe now calls the real lookup with the PAX registry.

- **1 (HIGH) - vacuous probes replaced.**
  - declarations: ``rules_hooks.covered_components(registry)`` is the real consumer; a replaced
    key must name its gating registry in an explicit `_DECLARATION_GATES` map (20 entries:
    covert/exploration/GLS/ability entries plus `DATA_ONLY` for unit/tech stats read from the
    content set's overlaid data). A new official declaration for a replaced key with no entry
    fails the guard.
  - leader unlocks: `leaders.unlock_predicate` compared by identity with the official predicate
    table / condition-text table, plus `has_event_unlock` with the official-vs-PAX hook
    distinction.
  - relic agent: `relic_actions.is_agent_relic` (reads the bound registry).
  - Covert: behavioural - `agenda_phase.reveal_agenda` on a deck of Covert + a law; the probe
    asks whether the hidden card was drawn.
  - Predictive Intelligence: `agenda_phase.predictive_ready` on a state holding `pi`.
  - GLS: `space_cannon.gls_exhaust_available` (the Space Cannon panel flag).
  - DMZ: behavioural - `exploration._apply_attach` on a planet with an infantry; the probe asks
    whether the official "ground forces to orbit" branch ran.
- **2 (HIGH) - identity, not "any registration".** `effect_for`/`inputs_for`/`ability_for` are
  asserted to return exactly the registered variant function (identity with `_VARIANT_*`) or
  `None`; official only under `inherit_official`.
- **3 (MED) - AST coverage.** The scan now matches both `variants.official_active(...)` and
  `from src.core.variants import official_active`, and every `GATED_REGISTRIES` entry must carry a
  callable `serves_official` probe. Three faction hook files that ask the gate directly
  (arborec/mentak/nekro) are attributed to the hook / promissory entries. The remaining hole is
  documented in the test docstring: a table keyed by component id that never calls the gate is
  not detectable without heuristics - the written list is the contract.
- **4 (MED) - read-only status.** `pax_component_status` no longer calls
  `declare_numbers_only_objective`. The T-0092 numbers-only logic is DERIVED
  (`objective_progress.numbers_only_logic_for`) and `logic_for`/`variant_objective_registered`
  are read-only; `declare_numbers_only_objective` remains only as optional explicit seeding.
  `test_pax_status_is_read_only` pins it, and guard test 5 computes "registered" independently
  (raw `_VARIANT_*` tables), so it is not circular.
- **5 (MED) - `variant=` API.** `test_a_variant_declaration_counts_only_in_pax` uses the public
  `declare_data_driven(..., variant="black_spectrum")` inside `temporary_hooks()` (which now also
  snapshots the declaration sets) and asserts both halves: covered in PAX, absent officially.
- **6 (MED) - `inherit_official`.** `_leaks()` returns `[]` for inherited keys (the official
  version is in play by design); tests 3-5 use it, so they skip/handle inherit exactly like 1-2.
- **7 (LOW)** `faction_components._flag` decides every flag table (the variant-registration
  skip is only to distinguish the variant flag from the official one).
- **8 (LOW)** `covered_components(registry)` keeps the raw key and adds its gate key
  (`unlocks:<leader>` + `leaders:<leader>`); `test_covered_components_keeps_raw_unlock_keys`
  pins both.

Reviewer experiments (run, then reverted - no experiment marker left in the tree):

1. `rules_hooks.declare_data_driven("technologies:amd")` (a replaced technology with no gate
   entry) -> `test_side_registries... [technologies:amd]` + `test_no_replaced_key_leaks_anywhere`
   fail: **2 failed, 241 passed**.
2. `leaders.unlock_predicate` made to ignore the gate -> 15 leader keys fail:
   **15 failed, 228 passed**.

QA after the fixes (this session):

- `uv run pytest -q tests/test_pax_catalogue_guard.py tests/test_variants.py tests/test_pax_coverage.py`
  -> **1252 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  -> **7824 passed, 1 failed, 112 skipped**. The one failure is
  `tests/test_settle_label_classification.py::test_every_literal_label_is_classified`
  (`reaction-settings:strategy-window:` in the parallel session's modified
  `src/api/routers/reaction_settings.py`); not touched by this ticket, reported not fixed.
- `uv run ruff check src tests` -> **All checks passed!**
- `uv run mypy src tests` -> **Success: no issues found in 747 source files**.
- `uv run python -m src.audit.pax_coverage --write` -> byte-identical report (statuses unchanged:
  coded 12 / inherits 0 / text-only 222 / official 7).

Skipped: `tests/engine/` (ticket QA excludes it), frontend.

Open questions:

- `_DECLARATION_GATES` is a written whitelist for official declarations of replaced keys. A
  stage ticket that adds a PAX registration is handled automatically (`variant_registered`
  short-circuits); a new OFFICIAL `declare_*` for a replaced key must add its gating registry
  there, which is exactly the guard's signal.
- The unrelated `reaction_settings.py` label failure belongs to the parallel session's in-flight
  work.

