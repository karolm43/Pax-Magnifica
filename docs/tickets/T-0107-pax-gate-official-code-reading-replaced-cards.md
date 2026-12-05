---
id: T-0107
title: Official abilities that read a replaced PAX card by id obey the gate; static guard against new id literals
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game an official faction ability never applies the **official** behaviour of a card PAX replaced: Mentak
Pillage is not refused because the target holds the PAX Promise of Protection, Nekro Technological Singularity is not
blocked by the PAX Antivirus, and Arborec Mitosis does not offer the official Letani Behemoth DEPLOY conversion. An
official game behaves exactly as today. A static guard stops new code from checking a replaced card by a hardcoded id
without going through the gate.

## Context

- Source: `docs/rules/R67.md` §67.8 point 7 and the "Interim state" paragraph (a replaced card without a PAX
  registration is inert, even where its text repeats the official one). Pure variant infrastructure — no rulings report.
- Explore audit 2026-12-05 (orchestrator session), class A leaks:
  - `src/core/hooks/factions/mentak.py:225` — Pillage refuses a target holding `pop` (Promise of Protection).
  - `src/core/hooks/factions/nekro.py:468` — Technological Singularity blocked via `antivirus_protects`.
  - `src/core/hooks/factions/arborec.py:114,137,187` — Mitosis `_has_mech_option` / `mitosis_inputs` /
    `declare_player_option` grant the DEPLOY conversion when the mech variant is `arborec_mech`.
- Class C (official card reading a replaced card whose PAX text keeps that clause — card stage, **not** this ticket):
  `l1z1x.py:481` (`amd`), `argent.py:521` (`amd`), `cabal.py:134` (`cabal_spacedock2`), `naalu.py:132` (`gift`),
  `bastion.py:493` (`helios2`), `planets_legendary.py:427` (`emelpar`), `winnu.py:646` (`*_sftt`). Mere ownership checks
  ("player owns technology X") are fine — the id stays in PAX. Class B (display/lookup) ≈16 literals — harmless.
- Gate: `variants.official_active` / `entry_active` / `active_entries` (T-0095, T-0096). Guard home:
  `tests/test_pax_catalogue_guard.py` (T-0098).

## Steps

1. `mentak.py`, `nekro.py` — the note checks apply only when the note's `promissory_notes:<template>` is official-active
   (or a PAX registration declares the same restriction).
2. `arborec.py` — the Mitosis mech conversion (option, inputs, player-option declaration) applies only when
   `units:arborec_mech` is official-active.
3. New `tests/test_pax_gate_cross_card.py`: PAX ⇒ Pillage allowed against a PAX Promise of Protection holder,
   Singularity not blocked by PAX Antivirus, Mitosis offers no mech conversion with the PAX Letani Behemoth;
   official ⇒ all three unchanged.
4. Static guard in `tests/test_pax_catalogue_guard.py` (or a sibling test): scan `src/core/**/*.py` for quoted string
   literals equal to a replaced component id from the live PAX `variant_replaced`; every hit must be in an explicit
   allowlist with a one-word class (`gated`, `ownership`, `display`, `combo-stage`, `registration`) and the file. A new
   unlisted literal fails the test. Seed the allowlist from the audit above plus whatever the scan finds; a hit that is a
   real leak is fixed, not allowlisted.

## Done when

- The three leaks are gated; PAX + official tests prove it.
- The static guard passes and fails on a deliberately added literal (describe the experiment in `## Result`).

## QA

```bash
uv run pytest -q tests/test_pax_gate_cross_card.py tests/test_pax_catalogue_guard.py tests/factions/test_mentak.py tests/factions/test_nekro.py tests/factions/test_arborec.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

(Use the real faction test file names; list them in `## Result`.)

## Out of scope

- Class C combos (card stage tickets). Any PAX card effect. Frontend.

## Result

Renumbered from T-0102 (a parallel session owns the frontend T-0102); all test docstrings say T-0107.

### Changed files

- `src/core/hooks/factions/mentak.py` — `pillage_reason` applies the Promise of Protection
  refusal only while `promissory_notes:pop` is official-active (`variants.official_active`).
- `src/core/hooks/factions/nekro.py` — `antivirus_protects` returns False unless
  `promissory_notes:antivirus` is official-active; Technological Singularity is no longer
  blocked by the PAX note.
- `src/core/hooks/factions/arborec.py` — `_mech_deploy_active` gates the Letani Behemoth DEPLOY:
  `_has_mech_option`, `mitosis_inputs` and the `mech|` branch of `mitosis` all require
  `units:arborec_mech` to be official-active. The module-level `declare_player_option` is the
  official declaration and is already dropped for PAX by `covered_components(registry)`; a
  comment states it and the test asserts it.
- `tests/test_pax_gate_cross_card.py` (new, 6 tests) — official ⇒ all three unchanged; PAX ⇒
  Pillage against a PAX Promise holder works, Singularity ready despite the PAX Antivirus,
  Mitosis offers no mech option and refuses a forced `mech|` choice.
- `tests/test_pax_literal_guard.py` (new, 8 tests) — the static scan. Per the orchestrator's
  instruction it is a sibling of `tests/test_pax_catalogue_guard.py` (T-0098 is being edited in
  parallel), not an append to it. It scans every string literal in `src/core/**/*.py` equal to
  an id of the live `StaticDataRegistry(content_set=PAX).variant_replaced`, and requires each
  hit to be listed per file under one class (`gated`, `ownership`, `display`, `combo-stage`,
  `registration`); it also fails on stale entries and on a listed file whose hits changed.
  77 files / 344 (file, id) pairs are seeded from the scan, matching the audit: class A =
  `gated`, `l1z1x`/`argent` `amd` = `ownership` (the audit's ownership exemption), the other
  class C sites = `combo-stage`, official hook/table keys = `registration`, vocabulary
  collisions (`tactical`, `secret`, `st`, `mr`, attachment id `dmz`) = `display`.
  Documented blind spots: full component-key literals (`"action_cards:tactical"`) and suffix
  checks (`endswith("sftt")`, winnu.py:646) are not bare-id equalities and already go through
  the normal registries (class C combos).

### QA (run in this session)

- `uv run pytest -q tests/test_pax_gate_cross_card.py tests/test_pax_literal_guard.py
  tests/test_pax_catalogue_guard.py tests/factions/test_mentak.py tests/factions/test_nekro.py
  tests/factions/test_arborec.py` → **1320 passed** (the sibling guard added to the command).
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → **7820 passed, 1 failed,
  112 skipped**. The one failure is `tests/test_settle_label_classification.py:268`
  (`reaction_settings.py:54: 'reaction-settings:strategy-window:' is not classified`), an
  in-flight file from another parallel ticket (`src/api/routers/reaction_settings.py` is
  modified in the worktree); it touches no PAX code and is unrelated to this ticket.
- `uv run ruff check src tests` → no issues.
- `uv run mypy src tests` → no issues.
- Per-file `ruff`/`mypy` on the five changed files → no issues.
- No skipped checks; frontend is out of scope.

### Deliberately added literal experiment

Added `_PAX_PROBE = "arborec_mech"` to `src/core/tactical.py` (a file allowed only the
`tactical` literal). `uv run pytest -q tests/test_pax_literal_guard.py` → **1 failed, 7 passed**:
`test_every_replaced_id_literal_is_classified` reported
`src/core/tactical.py:20 'arborec_mech'`. Reverted; guard → **8 passed**, `git diff` on
`tactical.py` empty.

### Open questions

- Step 1's "(or a PAX registration declares the same restriction)" is not coded here: R67 §67.8
  says the shared part comes back as the card's own PAX registration/`inherit_official`, which
  registers its own check. If a future PAX Promise/Antivirus/Letani Behemoth registration keeps
  the clause, it should add its own hook/option rather than re-enable these official branches.
- `tests/test_pax_catalogue_guard.py` was in flight during this block; its review version now
  lists `mentak.py`, `nekro.py` and `arborec.py` in `GATED_REGISTRIES` (and
  `units:arborec_mech` as `DATA_ONLY`), so `test_every_gate_caller_is_listed` passes. No edit
  was made to that file from this ticket.

### Review round (2026-12-05)

Findings 1-8 addressed; ticket back to `review`.

1. **HIGH - scoped, counted guard.** `tests/test_pax_literal_guard.py` now keys every read by
   `(file, scope, id)` with an expected count, where `scope` is the enclosing function qualname
   or `<module>` (module-level literal / constant declaration). A module constant holding a
   replaced id (`PROMISE = "pop"`) counts at `<module>` and once for every `Name` load in the
   module, so a second unguarded read, a moved read or a renamed function fails
   (`test_every_occurrence_is_classified_with_its_count`). The old flat table is gone.
2. **MED - `gated` is verified.** `test_gated_entries_call_the_gate_for_their_component_key`
   walks the scope AST (plus same-module helpers it calls, e.g.
   `_open_top_agenda -> covert_legislation_active`) for `variants.official_active` /
   `entry_active` / `active_entries` / `rules_hooks.variant_active*` whose argument statically
   resolves to that component's key (f-strings, module key constants and
   `promissory_play.effect_key(...)` are resolved). Reclassified: `agenda_phase._resolve`
   `covert` = `display`; `agenda_phase._resolve`/`cast_vote` `pi` = `ownership`,
   `predictive_ready` `pi` = `gated`; `space_cannon` `<module>` `gls` = `display` (vocabulary
   `_PENDING_KEYS`), `gls_exhaust_available`/`fire_offense` = `ownership`,
   `_gls_official` = `gated`; `mentak.promise_of_protection` / `_activated_mentak_system` /
   `promise_return` and `nekro._antivirus_condition` / `antivirus` / `<module>` = `registration`
   (they survive via `variant_active`). `l1z1x`/`argent` `amd` stay `ownership`;
   `cabal`/`naalu`/`bastion`/`planets_legendary`/`command_tokens` class C sites are
   `combo-stage`.
3. **MED - DMZ: premise fails, reported.** Verified with a new test
   (`test_pax_attaches_dmz_so_display_is_the_honest_class`) and T-0097's own
   `test_pax_dmz_does_not_run_the_official_branch` / `test_pax_dmz_still_blocks_placement`:
   **PAX does attach `dmz`** (the attachment is created before the official branch, and T-0097
   asserts `planet_attachments == {..., ["dmz"]}` and that it still blocks placement). So the
   `gated-upstream` premise is false; `planet_stats.is_demilitarized`,
   `strategy_cards.common.structure_problem`, `hooks/action_cards_board._is_demilitarized` and
   `exploration._apply_attach`/`resolve` stay `display`, with the reason written in the guard
   docstring. `exploration.py` was not changed.
4. **LOW - engine and api scanned.** `src/engine` (5 modules) and `src/api` (5 modules) are in
   the scan; every hit is command-token/deck vocabulary or a relic lookup, classified `display`.
5. **LOW - `_has_mech_option` takes the registry.** `arborec._has_mech_option(state, registry,
   player_id)`; `_mitosis_ready` passes `_registry()`, `mitosis_inputs` passes its own argument.
6. **LOW - behavioural PAX Mitosis assertion.** Removed the `covered_components(pax)` claim;
   the test asserts `_has_mech_option` False, no mech option, and that a forced `mech|` choice
   raises. It keeps passing when PAX Letani Behemoth gets its own registration.
7. **LOW - API flow scenario.** `tests/factions/test_flows_mentak.py`:
   `test_pax_promise_of_protection_nie_blokuje_pillage` (`@covers("abilities:pillage",
   "promissory_notes:pop")`) creates a PAX game through `/game/new`, puts the note in the
   holder's play area by God-Mode (the PAX note is inert, so it cannot be played today), runs a
   real transaction and accepts the real Pillage offer. `tests/factions/flow_harness.py` got a
   backward-compatible `pax=False` kwarg that sends `"pax": true`.
8. **NIT.** `nekro.antivirus_protects` docstring rewritten; the tautological
   `promissory_play.effect_key("pop")` assert was removed.

QA (review round):

- `uv run pytest -q tests/test_pax_gate_cross_card.py tests/test_pax_literal_guard.py
  tests/test_pax_catalogue_guard.py tests/factions/test_mentak.py tests/factions/test_nekro.py
  tests/factions/test_arborec.py tests/factions/test_flows_mentak.py
  tests/factions/test_flow_coverage.py tests/test_pax_gate_exploration_tech.py` -> **1351 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> **7842 passed, 1 failed,
  112 skipped**; the failure is still `tests/test_settle_label_classification.py:268`
  (`reaction_settings.py:54`, another ticket's in-flight file) - reported only.
- `uv run ruff check src tests` -> no issues. `uv run mypy src tests` -> no issues.

Experiments (both reverted; `tests/test_pax_literal_guard.py` green afterwards):

- Duplicated gated literal without a gate: a new `_pax_probe_unguarded` in `mentak.py` reading
  `PROMISE` -> guard failed with
  `mentak.py:_pax_probe_unguarded 'pop' x1 is not classified`.
- Deleted the `official_active` term from `mentak.pillage_reason` -> guard failed on both the
  count (`pillage_reason 'pop' expected x2, found x1`) and the verified gate
  (`<module>` and `pillage_reason` read `'pop'` without a matching gate call).

Changed in the review round: `src/core/hooks/factions/nekro.py` (docstring),
`src/core/hooks/factions/arborec.py` (registry parameter),
`tests/test_pax_literal_guard.py` (rewritten: 2035 lines, 86 files, 619 scoped keys, 12 tests),
`tests/test_pax_gate_cross_card.py`, `tests/factions/test_flows_mentak.py`,
`tests/factions/flow_harness.py`. `mentak.py` ended the round byte-identical to the previous
round (both experiments reverted).


