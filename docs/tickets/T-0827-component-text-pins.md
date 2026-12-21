---
id: T-0827
title: Every component's card text is pinned to the version it was last verified against
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

The project knows, for every card, ability and leader, which wording of its text the implementation was checked
against. When the text in the card data changes, that component is flagged as "text changed since verification"
until someone re-checks it, so the game cannot keep playing an old version of a card without anyone noticing.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09" (pins file is the dated artefact; seed rule).
- Component text access: `ComponentBase.texts`, `window`, `raw` (`src/core/components.py:86-94`), catalog
  `get`/`all` (`:448-454`). Existing text accessor to mirror: `src/audit/compliance_sweep.py:590-596`
  `_catalog_text` (joins `texts`, adds agenda `raw["target"]`). Hash = sha256 over a normalised JSON of
  `{texts, window}` (sorted keys, stripped whitespace); numbers live inside the text (`src/core/card_amounts.py:169-189`).
- Component key format = the compliance sweep key (`"<category>:<id>"`, e.g. `action_cards:sabo1`); content sets
  official and PAX each get their own section in the pins file.
- Seed rule: all components at their current hash with `"verified": "baseline-2026-12-20"`, except components whose
  asset `texts`/`window` changed between the last review wave `80eb709f` (2026-12-12) and `HEAD`
  (`git diff --name-only 80eb709f..HEAD -- assets/`; compare old vs new JSON per id) -> `"verified": null`
  (unverified). The seeding is a one-off function in the module (`--seed`), not a separate script.
- Single-component review packet: reuse `src/audit/text_vs_code.py` rendering (`_render_entry`, text block
  `:709-716`) for one key.
- JSON registry patterns: `tests/pax_rulings_status.json` (`"_doc"` header key).

## Steps

1. `+src/audit/text_pins.py` - pure functions: `component_hash(component) -> str`; `load_pins(path)`;
   `check(registry, pins) -> list[PinIssue]` with kinds `unverified` (no pin or `verified` null),
   `text_changed` (hash differs), `stale_pin` (pinned key no longer in catalog). CLI:
   `--seed` (rule above, writes the file), `--pin <key> --by <T-xxxx|user>` (store current hash + date + by),
   `--packet <key>` (print the single-component review packet), `--check` (exit 1 on issues, list them).
2. `+docs/audit/text_pins.json` - written by `--seed`; header `"_doc"` explains fields and the re-pin procedure.
3. `+tests/test_text_pins.py` - hash is stable across key order/whitespace; a changed text yields `text_changed`;
   a removed component yields `stale_pin`; `--pin` clears the issue; the committed pins file loads and covers every
   official and PAX catalog component (no key missing).
4. `## Result` lists every component seeded as unverified (these become the first re-verification batch).

## Done when

- `docs/audit/text_pins.json` exists and covers every component of both content sets.
- Editing one card's text in a test copy of the catalog flips exactly that key to `text_changed`.
- Unverified seed list is reported.

## QA

```bash
uv run pytest -q tests/test_text_pins.py tests/test_text_vs_code.py
uv run python -m src.audit.text_pins --check
uv run ruff check src/audit/text_pins.py tests/test_text_pins.py
uv run mypy src/audit/text_pins.py tests/test_text_pins.py
```

Note: `--check` may exit 1 because of seeded `unverified` keys; that is expected and reported, not a QA failure.

## Out of scope

- `src/audit/compliance_sweep.py` and `src/audit/gate.py` (T-0828).
- Re-verifying the unverified components (director tickets after this one).
- Pinning code (only asset text/window are pinned).

## Result

> **Attempt 1 superseded** - see `### Attempt 2` and `### Attempt 3` below.

### Changed files

- `+src/audit/text_pins.py` - `component_hash(component)`, `load_pins(path)`, `save_pins(pins, path)`,
  `section_for(content_set)`, `catalog_components(registry)`, `check(registry, pins) -> list[PinIssue]`
  (kinds `unverified`, `text_changed`, `stale_pin`), `pin_component(...)`, `changed_component_keys(...)`,
  `seed_pins(...)`, `build_packet(key, registries)` and CLI `--seed` / `--pin KEY --by WHO` /
  `--packet KEY` / `--check`. Pinned universe = every catalog component key `<category>:<id>` of both
  content sets (tokens and decks skipped: no card text), same keys as the compliance sweep. Hash payload =
  sorted-keys JSON `{texts, window}` with whitespace collapsed and agenda `raw["target"]` included.
- `+docs/audit/text_pins.json` - seeded 461 official + 476 pax pins with `_doc` header; 0 official and
  34 pax keys `verified: null`.
- `+tests/test_text_pins.py` - hash stability across key order/whitespace; one changed text flips exactly
  that key to `text_changed`; removed component yields `stale_pin`; missing pin / null `verified` yields
  `unverified`; `pin_component` clears unverified and `text_changed` (date + `by`) and ignores unknown keys;
  committed file covers every official and PAX catalog component; packet renders one component.

### QA

- `uv run pytest -q tests/test_text_pins.py tests/test_text_vs_code.py` -> **25 passed** (71.76s).
- `uv run ruff check src/audit/text_pins.py tests/test_text_pins.py` -> **No issues found**.
- `uv run mypy src/audit/text_pins.py tests/test_text_pins.py` -> **No issues found**.
- `uv run python -m src.audit.text_pins --check` -> exit **1**, **34 issues**, all `pax: unverified`
  (the seeded keys below; no `text_changed`, no `stale_pin`) - expected per ticket note.
- Skipped: full suite (not requested); frontend checks (no frontend change).

### Anti-vacuity

Production code temporarily disabled (whitespace normalisation off, `unverified` / `text_changed` /
`stale_pin` branches disabled, `pin_component` update disabled), then restored:
- `tests/test_text_pins.py::test_hash_is_stable_across_key_order_and_whitespace` failed at line 68
  `assert component_hash(first) == component_hash(second)`.
- `tests/test_text_pins.py::test_changed_text_flips_exactly_that_key_to_text_changed` failed at line 86
  `assert [(issue.key, issue.kind) for issue in issues] == [("action_cards:a", "text_changed")]`
  (`AssertionError: assert [] == [('action_cards:a', 'text_changed')]`).
- `tests/test_text_pins.py::test_removed_component_yields_stale_pin` failed at line 96
  `assert [(issue.key, issue.kind) for issue in issues] == [("action_cards:b", "stale_pin")]`.
- `tests/test_text_pins.py::test_missing_pin_and_null_verified_are_unverified` failed at line 105
  (`AssertionError: assert [] == [('action_cards:a', 'unverified')]`).
- `tests/test_text_pins.py::test_pin_clears_the_issue` failed at line 117
  (`AssertionError: assert [] == [('action_cards:a', 'unverified')]`).
- `tests/test_text_pins.py::test_pin_clears_text_changed_and_ignores_unknown_keys` failed at line 138
  `assert [i.kind for i in check(registry, pins)] == ["text_changed"]`.
Restored: all 8 tests green (`Pytest: 8 passed`).

### Components seeded as unverified (all in the `pax` section; 34)

`action_cards:abs`, `action_cards:hack`, `action_cards:lucky`, `action_cards:overrule`,
`action_cards:salvage`, `action_cards:tactical`, `agendas:arbiter`,
`promissory_notes:<color>_sftt`, `promissory_notes:malevolency`,
`public_objectives:amass_wealth`, `public_objectives:become_legend`,
`public_objectives:build_defenses`, `public_objectives:centralize_trade`,
`public_objectives:control_borderlands`, `public_objectives:engineer_marvel`,
`public_objectives:galvanize`, `public_objectives:golden_age`,
`public_objectives:infrastructure`, `public_objectives:intimidate`, `public_objectives:lead`,
`public_objectives:make_history`, `public_objectives:manipulate_law`,
`public_objectives:massive_cities`, `public_objectives:monument`,
`public_objectives:outer_rim`, `public_objectives:protect_border`,
`public_objectives:raise_fleet`, `public_objectives:revolutionize`,
`public_objectives:sway_council`, `public_objectives:trade_routes`,
`public_objectives:vast_reserves`, `secret_objectives:dhw`, `secret_objectives:fsn`,
`secret_objectives:pem`.

These are the PAX components whose asset texts/window changed between `80eb709f` and `HEAD`
(`black_spectrum` action cards/objectives/promissory notes, `absol` agenda `absol_arbiter`).
Non-catalog faction components changed in the same asset diff (leaders, technologies, units,
breakthroughs) are outside this ticket's pinned universe (`ComponentBase` catalog entries only).

### Open questions

- None for this ticket. Note for T-0828: `check(registry, pins)` takes a `StaticDataRegistry` (or any
  object with `content_set` + `catalog`) and reads the section via `section_for(content_set)`
  (`official` / `pax`).

### Attempt 2 (rework after combined review)

Findings addressed:

1. **Tests that bite** - the committed-pins test now also asserts every `check()` issue against
   `docs/audit/text_pins.json` is `unverified` (no `text_changed` / `stale_pin`; removed attachment
   pins would fail). Added unit tests for `changed_component_keys` (canned `_git_output`: changed
   text, unchanged text, PAX replacement entry -> target key, git failure message), `seed_pins`,
   agenda `raw["target"]` changing the hash, `_git_output` OSError, `--seed` refusal, missing pins
   file exit 2.
2. **Seed reads the working tree** - `changed_component_keys` compares `git show 80eb709f:<path>`
   against `ROOT / relative` (absent file = no entries), so an uncommitted asset edit is seeded
   unverified.
3. **Seed overwrite guard** - `--seed` refuses when `docs/audit/text_pins.json` exists unless
   `--force`; it prints `N non-baseline verification(s) would be discarded` and exits 2. The
   "rebuild the seed" advice was removed from `_doc`.
4. **Git robustness** - `_git_output` catches `(OSError, subprocess.SubprocessError)` -> `None`
   (pattern `compliance_sweep.py:1304-1310`); a failing `git diff` raises/prints a clear error;
   `_entries_by_id` treats a dict-shaped file as one entry; `_asset_key` mirrors
   `VariantLoadPlan.overlay` precedence (enabled source -> own id; non-enabled must be a plan
   source; replacement target+selected first, then `admits` own id).
5. **No vacuous attachment pins** - `catalog_components` skips categories whose `CategorySpec` has
   no `text_fields` (attachments, plus tokens/decks); `_doc` and the module docstring say so.
6. **Scope decision recorded** - pins stay catalog `ComponentBase` components only (ticket Steps).
   Leaders, abilities, technologies, units, breakthroughs and factions are **not** pinned; that is
   a follow-up for the director, not added here.
7. **Nits** - `--pin`/`--packet` branches use `is not None`; packet label uses the content-set key
   from `variants` (`official` / `pax-1.1`); `_registries()` iterates `variants.CONTENT_SETS`;
   missing pins file prints `pins file not found: ...` and exits 2 (distinct from 1 = issues).
   `text_vs_code.entry_for(...)` helper added and used by both `collect` and the text_pins packet
   to remove the duplicated entry construction.

Re-seed (`--seed --force` after the category skip): `docs/audit/text_pins.json` went from
461/476 to **439 official / 454 pax** pins - exactly the 22 `attachments:*` keys removed from each
section, no other key added, changed or dropped; still **34 `pax` unverified**, 0 official.

QA (Attempt 2):

- `uv run pytest -q tests/test_text_pins.py tests/test_text_vs_code.py` -> **33 passed** (39.33s).
- `uv run ruff check src/audit/text_pins.py src/audit/text_vs_code.py tests/test_text_pins.py` ->
  **No issues found**.
- `uv run mypy src/audit/text_pins.py src/audit/text_vs_code.py tests/test_text_pins.py` ->
  **No issues found**.
- `uv run python -m src.audit.text_pins --check` -> exit **1**, **34 issues**, all `pax: unverified`.
- `uv run python -m src.audit.text_pins --seed` (existing file, no `--force`) -> exit **2**,
  `refusing to overwrite ...: 0 non-baseline verification(s) would be discarded; pass --force to re-seed`.
- Anti-vacuity: with target hashing, working-tree read, changed->null seed, git OSError catch,
  seed refusal and missing-file exit code disabled, **8 tests failed** (agenda target hash,
  seed_pins, both changed_component_keys tests, `_git_output`, committed pins kinds, seed refusal,
  missing pins exit 2); restored -> **33 passed** again.

### Attempt 3 (last round)

1. **Seed diff covers the working tree** - `changed_component_keys` now runs
   `git diff --name-only 80eb709f -- assets/` (review commit against the working tree: committed,
   staged and unstaged edits to tracked files), so an uncommitted edit to a file with no committed
   change in the range is compared and seeded unverified. The docstring states the exact form and
   documents the limitation: untracked new asset files are not listed by `git diff` and are not
   detected. Tests capture `_git_output` calls and assert the exact diff arguments
   `["diff", "--name-only", "80eb709f", "--", "assets/"]` and the `show 80eb709f:<path>` call.
2. **`--force` guard** - `--seed` refuses only when the existing file has >0 non-baseline
   verifications (`non_baseline_verifications` count); a baseline-only file re-seeds without
   `--force`. The refusal test keeps the non-baseline case; a new test re-seeds a baseline-only
   file without `--force` and asserts the updated hash.
3. **API defaults** - `load_pins(path: Path = PINS_PATH)` / `save_pins(pins, path: Path = PINS_PATH)`
   restored; `main()` passes `PINS_PATH` explicitly.
4. **CLI validation** - `--by` must match `user` or `T-\d+` (`parser.error` otherwise); `--force`
   without `--seed` is a `parser.error`. Test added for both rejections.
5. **Ticket** - the Attempt 1 `## Result` block is marked superseded.

Committed pins file unchanged (no re-seed): **439 official / 454 pax**, 0 official + 34 pax
unverified, 0 non-baseline verifications.

QA (Attempt 3):

- `uv run pytest -q tests/test_text_pins.py tests/test_text_vs_code.py` -> **35 passed** (57.40s).
- `uv run ruff check src/audit/text_pins.py src/audit/text_vs_code.py tests/test_text_pins.py` ->
  **No issues found**.
- `uv run mypy src/audit/text_pins.py src/audit/text_vs_code.py tests/test_text_pins.py` ->
  **No issues found**.
- `uv run python -m src.audit.text_pins --check` -> exit **1**, **34 issues**, all `pax: unverified`.
- Anti-vacuity: with the diff command reverted to `80eb709f..HEAD`, the refusal condition forced
  true, and the `--by` / `--force` validations removed, **4 tests failed** (`changed_component_keys`
  diff-args assertions x2, `test_seed_reseeds_baseline_only_file_without_force`,
  `test_cli_rejects_bad_by_and_force_without_seed`); restored -> **35 passed**.
