---
id: T-0452
title: Flow scenario coverage is counted per content set
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

"Tested" in the PAX content set means a scenario actually ran that card with its PAX text. Today one scenario in
the official set also marks the PAX card as tested, even when the PAX text differs (259 PAX-changed components),
so the PAX row of the gate looks better than the truth.

## Context

- `@covers`: `tests/factions/flow_harness.py:48` (`COVERS_ATTR`), `:62-69` (`covers(*component_keys)`); key shape
  `"<category>:<id>"` (`:9`). PAX runs are `Flow(..., pax=True)` (`flow_harness.py:141`) with a `pax_registry`
  fixture (example `tests/factions/test_flows_agendas.py:25-32`; per-set pairs `:121-127` PAX vs `:157-164`
  official; `tests/factions/test_flows_unit_upgrades.py:425-435`).
- Guard: `tests/factions/test_flow_coverage.py:73-80` `scenario_covers()` unions all keys into one set.
- Sweep: `src/audit/compliance_sweep.py:292-296` reads the guard; credits both sets at `:1030-1032` and
  `flow=component.key in covers` at `:1074`.
- Same-text check already exists: `src/audit/component_windows.py:716-724` (`same_as_official`) and
  `src/audit/text_vs_code.py:1348-1362`. Reuse it; if it has to be shared, move it into one helper in `src/audit/`
  and import it from both - never a third copy.
- Rule after this ticket:
  - official set: credited by unprefixed keys only;
  - PAX set: credited by `pax:<category>:<id>` keys, and by unprefixed keys only when the component's PAX text is
    identical to the official one (or the component is official-only data the PAX set inherits unchanged).

## Steps

1. `tests/factions/flow_harness.py` - `covers` accepts `pax:<category>:<id>`; document it in the module docstring.
2. `tests/factions/test_flow_coverage.py` - `scenario_covers()` returns keys per set; catalog validation strips
   `pax:` and checks the id against the PAX catalog. New guard test: a scenario whose body builds
   `Flow(..., pax=True)` must carry at least one `pax:` key (AST check, like the other guard tests in the file).
3. Relabel: every scenario under `tests/factions/test_flows_*.py` that runs with `pax=True` gets `pax:` keys
   (grep `pax=True`). A scenario that is parametrised over both sets lists both keys. Keys only; no scenario
   logic changes.
4. `src/audit/compliance_sweep.py` - apply the rule above in `collect()` (`:1030-1032`, `:1074`).
5. `tests/test_compliance_sweep.py` - cases: a PAX-changed component covered only by an official scenario is
   `untested` in PAX; the same with a `pax:` key is `ok`; an identical-text component covered by an official key
   is `ok` in both sets.
6. Run both `--write` commands locally; list the new PAX untested components in `## Result` (expected to rise -
   that is the point). Do not stage the generated files.

## Done when

- The guard rejects a PAX scenario without a `pax:` key; all relabelled scenarios pass unchanged.
- PAX row B counts only PAX-text scenarios (or identical text); the untested list is in `## Result`.
- `### Anti-vacuity`: the sweep cases of step 5 fail with step 4 reverted.

## QA

```bash
uv run pytest -q tests/factions/test_flow_coverage.py tests/test_compliance_sweep.py tests/test_gate.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy tests/factions src/audit/compliance_sweep.py tests/test_compliance_sweep.py
```

## Out of scope

- Writing new scenarios for the newly untested PAX components (the director tickets them from `## Result`).
- `@pax_ruling` credit (T-0453), objectives and superseded ids (T-0451).

## Result

Status: review. Flow-scenario coverage is now counted per content set: unprefixed `@covers` keys
credit the official set only; `pax:<category>:<id>` keys credit the PAX set; an unprefixed key
credits a PAX component only when its PAX text is identical to the official one.

### Changed files

- `tests/factions/flow_harness.py` - `PAX_KEY_PREFIX = "pax:"`; module/`covers` docstrings document
  the per-set keys; the lab snapshot strips the prefix for its file name.
- `tests/factions/test_flow_coverage.py` - `scenario_covers()` returns `{content_set: keys}`
  (PAX keys stored stripped); catalog validation is per set (`_known_keys` over that set's
  registry, bundle keys included - `interactive_components` alone misses e.g. the PAX
  `leaders:xxchaagent`, an "At any time" window use); new AST guard
  `test_pax_scenarios_carry_a_pax_key`. `test_kazdy_...` keeps the union of both sets on purpose:
  it asks that a scenario exists at all (8 components only ever had a PAX scenario -
  `technologies:ah`, `leaders:l1z1xcommander`, `technologies:is`, `technologies:sdn2`,
  `technologies:cl2`, `technologies:mr`, `technologies:pws2`, `technologies:lgf`,
  `leaders:xxchacommander`); demanding official keys there would mean writing new official
  scenarios (out of scope). The per-set "tested" credit is the sweep's.
- `tests/factions/test_flows_*.py` (23 files) - keys only: all 107 `@covers` decorators on
  scenarios building `Flow(..., pax=True)` now carry `pax:` keys. No scenario builds both sets
  (checked by AST: no mixed `Flow` calls, no `pax` parametrisation), so no both-keys case exists.
- `src/audit/compliance_sweep.py` - `scenario_covers()` returns per-set frozensets;
  `_flow_credited()` applies the rule in `collect()` for both `tested` and the row `flow` flag;
  `_official_bodies()` (cached) is the same-text baseline. No new helper module: the same-text
  check reuses the sweep's own component bodies (`_components`/`_catalog_text`, the same bodies
  `text_vs_code` compares - its entries are built on the sweep list). The `component_windows`
  identity (name+body+window+kind+optional, non-action-cards only) is broader than "text" and
  cannot cover action cards, so it was not reused; no third copy was added.
- `tests/test_compliance_sweep.py` - guard-reader test updated to the per-set shape; step-5 cases
  on real components (below).
- This ticket. `docs/audit` was regenerated locally for the counts below, then restored
  (`git checkout -- docs/audit`); nothing generated is staged.

Interpretation note for the reviewer: the AST guard covers scenarios that carry `@covers` (the
counted ones). 86 PAX scenarios carry no `@covers` at all - they are `@pax_ruling`-only or
uncounted by design and belong to T-0453 (out of scope here), so the guard does not demand a
`pax:` key from them.

### Before / after (gate row B, `compliance_sweep --write` + `gate --write`, then restored)

- Official: broken 0, untested 26 -> broken 0, untested 26 (unchanged).
- PAX: broken 0, untested 33 -> broken 0, untested 36 (ok 777 -> 774).

Newly untested in PAX (official scenario only, PAX text changed, no ruling test):

- `action_cards:dh1` (Direct Hit)
- `action_cards:overrule` (Overrule)
- `action_cards:salvage` (Salvage)

Two more PAX components lost flow credit but stay `ok` through a ruling test:
`technologies:lw2`, `technologies:so2`. No component gained flow credit.

### QA

- `uv run pytest -q tests/factions/test_flow_coverage.py tests/test_compliance_sweep.py tests/test_gate.py`
  -> 72 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions`
  -> 2126 passed, 2 xfailed (summary line verbatim).
- `uv run python -m src.audit.compliance_sweep --write` and `uv run python -m src.audit.gate --write`
  -> ran; row B above; generated files restored afterwards, not staged.
- `uv run ruff check tests/factions src/audit/compliance_sweep.py tests/test_compliance_sweep.py`
  -> no issues.
- `uv run mypy tests/factions src/audit/compliance_sweep.py tests/test_compliance_sweep.py`
  -> success, no issues in 90 files.

No QA command skipped.

### Anti-vacuity

Temporarily reverted `_flow_credited` in `src/audit/compliance_sweep.py` to the old union
behaviour (`key in official_covers or key in pax_covers`, edit-tool only), then ran
`uv run pytest -q tests/test_compliance_sweep.py -k "pax_changed or identical_text or flow_credit_rule"`:

- `test_pax_changed_component_covered_only_by_an_official_scenario_is_untested_in_pax` FAILED at
  `assert not pax_row.flow ...` (line 538: `pax_row.flow` was `True`, severity `ok`).
- `test_flow_credit_rule_per_content_set` FAILED at the official-set case
  (`abilities:y` credited by a `pax:` key under the union).
- 2 failed, 2 passed (the `dh2` pax-key and identical-text `ambush` cases, which were also ok
  before - they guard the other direction).

Change restored; rerun of the new tests: 5 passed (including the guard-reader test). The full
72-test batch above was rerun green after restoration.

### Step-5 cases (real components, `tests/test_compliance_sweep.py`)

- Changed + official-only -> PAX untested: `action_cards:dh1` (official ok, PAX `untested`, bodies differ).
- Changed + `pax:` key -> PAX ok: `action_cards:dh2`.
- Identical text + official key -> ok in both sets: `abilities:ambush` (no `pax:` key; bodies equal).
