---
id: T-0254
title: Night audit - one list of every component that does not fully work, official and PAX
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The user wants to know, without playing, which cards, leaders, technologies, notes, relics, agendas and
abilities do not do what their text says or cannot be used by a human player. Today that answer is spread over
six reports and guards. This ticket runs them all and merges the result into one list per content set, worst
first, so the morning can turn it into fix tickets.

## Context

- Guards and reports (read each module's docstring first):
  - `tests/test_ruling_coverage.py` + `tests/rulings_status.json` - rulings with status `gap` / `requires`.
  - `tests/factions/test_flow_coverage.py` - interactive components without an API scenario.
  - `src/audit/timing_reach.py` + `tests/test_timing_reach.py` - `dead_hooks`, `dead_hand`, `dead_effects`.
  - `src/audit/hook_coverage.py` (`--write` -> `docs/POKRYCIE_HOOKOW.md`) - components without a hook.
  - `src/audit/pax_coverage.py` -> `docs/PAX_COVERAGE.md` - PAX `partial` / `text-only`.
  - `src/audit/timing_catalog.py` (`--write` -> `docs/OKNA_CZASOWE.md`; never read that file in full, grep it).
  - `uv run python -m src.audit` - data audit.
- Components come from `registry.catalog` (`ComponentCatalog`), filtered by content set; never hardcode ids.
- Never touch or stage trailer files of the parallel session (`frontend/trailer/**`, `docs/trailer/**`).

## Steps

1. `+src/audit/compliance_sweep.py` - for `official` and `pax`, list every catalog component with: type, source,
   effect registered (y/n), effect inputs registered, playability/window provider, UI channel from `timing_reach`
   (auto / offer / hand / now / button / mod / rule / none), flow scenario (`@covers`) y/n, rulings `gap` /
   `requires` count, PAX status. Severity: **broken** = has card text with a game effect but no effect or no
   channel to the player; **untested** = works but no flow scenario / ruling test; **ok**. Reuse the functions of
   the modules above, do not copy their logic. CLI: `--write` writes the two reports below.
2. `+tests/test_compliance_sweep.py` - the sweep runs on both content sets, every catalog component appears
   exactly once, and a component known to be fully covered (pick one with an effect, a channel and a flow
   scenario) is `ok`.
3. `+docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md` and `+docs/audit/2026-12-09/COMPLIANCE_PAX.md` - generated
   by step 1: summary counts, then the **broken** table, then **untested**, grouped by component type.

## Done when

- `uv run python -m src.audit.compliance_sweep --write` regenerates both reports.
- Every guard listed in Context was run; their own pass/fail state is written at the top of each report.
- No behaviour change in `src/core/`, `src/api/`, `src/engine/`.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/test_timing_reach.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing any component; editing rulings, `rulings_status.json` or R sections.
- Trailer files of the parallel session.

## Result

### Changed files

- `+src/audit/compliance_sweep.py` - the sweep: `collect(registry)` builds one `Row` per
  component (type, source, effect, inputs, provider, channel, flow, ruling test + `gap`/`requires`,
  PAX status, severity, reason), `run_guards` runs the three guard files in their own pytest
  process plus the data audit in process, `render_markdown` writes the report, `main --write`
  regenerates both. No copy of guard logic: universe `hook_coverage.collect_rows`, implementation
  `rules_hooks.covered_components`, windows `timing_catalog` + `timing_reach`, ruling contract
  `tests/rulings.py`, decorators `@covers` / `@ruling` read statically.
- `+tests/test_compliance_sweep.py` - 14 tests: every component once per content set, severity is
  not vacuous (broken/untested/ok invariants), a known fully covered component is `ok`, the
  decorator readers see real IDs, the report puts guard state first, PAX status only for PAX.
- `+docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md` - generated: 38 broken / 177 untested / 558 ok
  of 773; guards 3/3 pass, data audit pass.
- `+docs/audit/2026-12-09/COMPLIANCE_PAX.md` - generated: 36 broken / 197 untested / 547 ok of
  780; guards 3/3 pass, data audit pass; dead hand 2, dead effect 1.
- `docs/tickets/T-0254-component-compliance-sweep.md` - status, this section.

Nothing in `src/core/`, `src/api/`, `src/engine/`, no other `src/audit` module, no ruling/R file,
no `tests/rulings_status.json`, no frontend, no `saves/`, no trailer file.

### QA (run in this session)

```text
uv run pytest -q tests/test_compliance_sweep.py tests/test_timing_reach.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
  37 passed in 41.34s
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
  Ruff: No issues found
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
  mypy: No issues found
uv run python -m src.audit
  Wynik: OK (same ostrzeżenia lub czysto), exit 0
uv run pytest -q tests/test_tickets.py
  6 passed in 1.08s
uv run python -m src.audit.compliance_sweep --write
  Wrote docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md
  Wrote docs/audit/2026-12-09/COMPLIANCE_PAX.md   (ran twice, identical hashes)
```

Skipped: no full-suite run (`-n auto`) - the change touches no runtime module; the ticket QA
above is the contract. `hook_coverage` / `pax_coverage` / `timing_catalog --write` were **not**
run, so `docs/POKRYCIE_HOOKOW.md`, `docs/PAX_COVERAGE.md` and `docs/OKNA_CZASOWE.md` are
untouched; their numbers are read in memory through the imported modules.

### Anti-vacuity

Three mutations of the production module, each reverted, new tests run before and after.

1. `_classify` returns `OK` for every row (classification disabled).
   `uv run pytest -q tests/test_compliance_sweep.py` -> **6 failed, 8 passed**:
   `test_unimplemented_components_are_broken[official]` and `[pax-1.0]` fail on
   `assert broken, "the sweep must still see the unimplemented cards"` (`assert ()`);
   `test_untested_rows_work_but_no_test_names_them[official]` and `[pax-1.0]` on `assert
   untested` (`assert ()`); `test_ok_rows_have_a_test[official]` and `[pax-1.0]` on
   `assert row.flow or row.rulings_tested, row.key` (`AssertionError: action_cards:abs`).
   Restored -> 14 passed.
2. `scenario_covers()` returns an empty set (the `@covers` reader ignored).
   -> **2 failed, 12 passed**: `test_a_fully_covered_component_is_ok` on `assert row.flow`
   (`AssertionError: assert False`) and `test_the_sweep_reads_the_guard_decorators` on
   `assert "promissory_notes:cavalry" in frozenset()`. Restored -> 14 passed.
3. `collect` drops every `action_cards` row (a silently incomplete list).
   -> **3 failed, 11 passed**: `test_every_component_appears_exactly_once[official]` and
   `[pax-1.0]` on `assert set(keys) == {row.key for row in hook_coverage.collect_rows(registry)}`;
   `test_pax_report_has_a_pax_status_and_official_report_does_not` on
   `assert 187 == 199` (status counter vs rows). Restored -> 14 passed.

### Open questions / notes for the morning

1. "Broken" follows the ticket ("no effect or no channel"): a component is broken when the engine
   registers nothing for it, or when `timing_reach` reports its window dead. A component that is
   implemented but whose player input is a component action is not called broken: `timing_reach`
   has no `action` channel, so the sweep derives it from the core action registries
   (`component_action`, `relic_actions`, `planet_abilities`, `promissory_play`,
   `faction_components.is_action`) and prints it as channel `action`.
2. In the PAX list a component whose PAX status is `coded` counts as implemented even when
   `covered_components` does not list it (side registries: exploration, relics, promissory notes).
   Without this the PAX report would show `explores/aw1..aw4` as broken while its own PAX column
   said `coded`.
3. Ruling-test attribution uses the guard's own map: faction clauses (`key#sentence`) and the
   `C_*` card sections of `tests/rulings.CARD_FILES` (action cards, agendas, relics, technology,
   promissory notes, events). Units, legendary planets and exploration have no section map there,
   so only a flow scenario can mark them tested - hence the 80 untested exploration cards and 19
   untested planets in the official list. If that is too coarse, a ticket should extend
   `CARD_FILES`/`_category_names` in `tests/rulings.py`; not done here (out of scope).
4. The report directory is fixed (`docs/audit/2026-12-09/`, as the ticket names it); re-running
   `--write` later overwrites the same two files. The content is deterministic (no timestamp).
5. Findings worth fix tickets, worst first: 19 of 20 galactic events have no code at all; 7-12
   faction units (TE/PoK upgrades, e.g. `absol_naaz_mech_space`, `ghemina_carrier2`,
   `naalu_mech`); 4 technologies (`ff2`, `iihq`, `nekroc4y`, `nekroc4r`); `promissory_notes:rider`;
   `leaders:orlandohero` and `leaders:naaluagent`; PAX dead windows (`leaders:xxchaagent`,
   `promissory_notes:fires`, `promissory_notes:gift`).

### Attempt 2 — review round (11 findings)

Attempt 2 supersedes the counts and the anti-vacuity block above; the files are the same four.

What changed in `src/audit/compliance_sweep.py`:

1. **Guard readers reused.** `ruling_marks()` is `tests.test_ruling_coverage.marked_ids()` (f-string
   `@ruling` IDs included: 4106, not 3986), `ruling_statuses()` is its `statuses()`,
   `scenario_covers()` is `tests.factions.test_flow_coverage.scenario_covers()`, and the component
   kinds are its `_KIND` (unit/technology via the enum name). The local AST readers are gone.
2. **Unit abilities under another key.** The engine key set is `covered_components(registry)` plus
   every active hook whose `hook_component_key` is the component (uncapped unit-source hooks), and
   a unit is also implemented through `UnitDef.required_tech_id`. Those rows are `via-unit`,
   never `broken`, and the same rule runs on both content sets (8 official / 9 PAX).
3. **Universe is the catalog.** `hook_coverage.collect_rows` plus the catalog categories it does
   not visit: public/secret objectives, attachments, generic cards, every agenda, border
   anomalies; only token and deck tables are skipped (documented in the report). 773 -> 899 rows
   official, 780 -> 916 PAX.
4. **Full card text.** The text is rebuilt from the catalog including the agenda `target` clause:
   `agendas:covert` (text only in `target`) is `ok`, not silently `ok` via "no text". A component
   with no text at all is the listed `no-text` bucket (22 attachments), never `ok`.
5. **Channel from core.** `action` comes from the core dispatch only (action-card timing spec,
   `effect_for` of a technology or a frontier card, `relic_actions.is_action_relic`,
   `planet_abilities.is_action_planet`, `promissory_play.is_action`, `faction_components.is_action`),
   no text sniffing. Implemented + zero channels is `broken` on both sets.
6. **PAX.** The card-level counts are `pax_coverage.collect_rows` + `row_status` (242 cards:
   `coded` 238, `official` 4 - the same as `docs/PAX_COVERAGE.md`), and the PAX report's guard
   header runs `tests/test_pax_ruling_coverage.py` plus its corpus figures (1122 in-force points,
   52 cited, `covered-by-flow` 26 / `todo` 1066).
7. **UTF-8.** Both source files rewritten as plain UTF-8 (the earlier PowerShell round trip had
   double-encoded the emoji); the reports are regenerated and a test asserts no mojibake marker in
   either file.
8. **Inline implementations.** A component id that is a whole string literal in a `src/core` rule
   module (activity/actor plumbing excluded: "rider" there is an activity verb) and has no channel
   is the `inline` bucket (HOOK-CANDIDATE), not `broken`: `technologies:ff2` (capacity/fleet pool),
   the 80 objectives (threshold/logic tables), `absol_naaz_mech_space`, PAX `absol_emergency1..4`.
9. **A status is not a test.** `rulings_tested` and the severity use `@ruling` / `@covers` marks
   only; `na` / `gap` / `requires` only feed the counts, and `_rulings_cell` prints `none` next to
   them. `technologies:x89`, `action_cards:counterstroke` etc. stay `untested`.
10. **PAX statuses.** Only the values `pax_component_status` really returns (coded, partial,
    inherits-official, text-only); `PAX_STATUS_OFFICIAL` is not used as a per-component value.
11. **Broken test.** `test_broken_rows_are_specific` asserts a per-row invariant for every broken
    row (no engine code, dead window, or no channel) plus concrete rows (`technologies:iihq`,
    `galactic_events:age_commerce`), not `any()`.

New counts (`--write`, deterministic, identical hashes on two runs):

- `COMPLIANCE_OFFICIAL.md`: 899 rows - **broken 29**, untested 164, ok 576, via-unit 8, inline 82,
  off-deck 13, no-effect 5, no-text 22; guards 3/3 pass + data audit pass.
- `COMPLIANCE_PAX.md`: 916 rows - **broken 32**, untested 184, ok 565, via-unit 9, inline 86,
  off-deck 13, no-effect 5, no-text 22; guards 4/4 pass + data audit pass; dead hand 2, dead
  effect 1.

Official broken (29): 19 galactic events, 3 technologies (`iihq`, `nekroc4y`, `nekroc4r`),
3 units (`ghemina_carrier2`, `naalu_mech`, `naalu_mech_omega`), 2 leaders (`orlandohero`,
`naaluagent`), `promissory_notes:rider`, `border_anomalies:void_tether`. PAX adds `fires`, `gift`
(dead hand windows) and `xxchaagent` (dead effect window).

QA (this round, run in this session):

```text
uv run pytest -q tests/test_compliance_sweep.py tests/test_timing_reach.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
  46 passed in 35.40s        (23 in tests/test_compliance_sweep.py)
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
  Ruff: No issues found
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
  mypy: No issues found
uv run python -m src.audit
  Wynik: OK (same ostrzeżenia lub czysto), exit 0
uv run pytest -q tests/test_tickets.py
  6 passed in 0.87s
uv run python -m src.audit.compliance_sweep --write
  Wrote both reports (ran twice, identical MD5/SHA256)
```

Skipped: no full-suite run; no `--write` of `hook_coverage` / `pax_coverage` / `timing_catalog`
(their tracked docs are untouched, the data is imported).

### Anti-vacuity (Attempt 2)

Seven mutations of the production module plus the mojibake check, each reverted; 23 tests before
and after each restore.

1. `ruling_marks()` -> empty (guard reader ignored) -> **1 failed**:
   `test_ruling_marks_are_the_guards_own` on `assert frozenset() == frozenset({'C...bery/2', ...})`.
2. Statuses counted as tests (`tested = ... or _named_by(named, frozenset(statuses))`) ->
   **3 failed**: `test_ok_rows_have_a_test[official]`, `[pax-1.0]` on
   `assert row.flow or row.rulings_tested, row.key` (`action_cards:counterstroke`) and
   `test_a_ruling_status_is_not_a_test` on `assert row.severity == UNTESTED` (`'ok'`).
3. `_via_unit_reason` returns `None` -> **3 failed**:
   `test_unit_ability_through_its_tech_key_is_not_broken[official]`, `[pax-1.0]` on
   `('units:cabal_spacedock2', 'inline', ...)` / `'inline' != 'via-unit'` and
   `test_review_buckets_are_listed` on `assert 'inline' == 'via-unit'`.
4. `_EXTRA_CATALOG = ()` (hook coverage only) -> **3 failed**:
   `test_every_catalog_component_appears_exactly_once[official]` and `[pax-1.0]` on the category
   set comparison, `test_review_buckets_are_listed` (StopIteration on `attachments:biotic`).
5. `_catalog_text` without the `target` clause -> **1 failed**:
   `test_agenda_text_keeps_the_target_clause` on `assert 'speaker draws the next card' in ''`.
6. `_action_channel` returns `False` for action cards -> **1 failed**:
   `test_a_component_action_is_a_channel` on `('action_cards:cripple', ())`.
7. The "implemented but no channel" rule removed -> **6 failed**: `test_untested_*` (a row with
   no channel is neither untested nor ok), `test_ok_rows_*`, `test_an_effect_without_a_channel_is_broken`
   (`assert 'ok' == 'broken'`) and `test_a_ruling_status_is_not_a_test`.
8. `test_reports_are_clean_utf8` failed against the pre-fix reports (mojibake marker in
   `COMPLIANCE_OFFICIAL.md`) and passes on the regenerated files - the check is not vacuous.

### Open questions (Attempt 2)

1. `border_anomalies:void_tether` is the one broken structural component: the asset says placing
   and moving tethers is automated, but players not treating the systems as adjacent is not
   enforced. Kept in the universe (its note claims a partial implementation); decide whether border
   anomalies belong to the card list at all.
2. `via-unit` rows show `Effect —` when the implementation lives on the upgrade technology key; the
   reason column names that key. A unit whose ability is registered only on a unit-source hook
   (`naaz_voltron`) shows `Effect ✔`.
3. The inline signal is an id-shaped heuristic: whole string literal in `src/core` outside
   `activity.py` / `actor.py`, and the row must have no channel. It catches the objective tables and
   `ff2`, but a component whose id happens to be a word used verbatim in a rule module could land
   there; the bucket is review-only.
4. Ruling-test attribution still uses `tests.rulings.CARD_FILES` (faction clauses + the six card
   files). Units, legendary planets and exploration have no section map, so they need a flow
   scenario to be tested; extending the guard is out of scope.
5. The PAX corpus is mostly `todo` (1066 of 1122 in-force points have a status, 52 are cited); the
   PAX report shows those figures in its header instead of hiding them.


