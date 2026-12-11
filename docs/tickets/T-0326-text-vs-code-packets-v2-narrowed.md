---
id: T-0326
title: Text-vs-code packets v2 - only the unclear components, one self-contained block each, with the code they need
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

A second, narrowed text-vs-code review becomes possible: instead of 2241 rows of which 798 came back `unclear`,
the packets hold only the components the first pass could not decide, each one self-contained (card text, ruling,
every line of code that decides the effect, the numbers), so a stronger model can answer `match` / `mismatch` /
`missing` with evidence instead of "not in the packet".

## Context

- User decision 2026-12-11: narrow the review, build a new packet script, run it with the stronger model (Muse
  Ember) - T-0328 runs it, T-0327 summarises it.
- First pass: T-0285 (`docs/tickets/T-0285-text-vs-code-overnight-review.md`, `## Result`), results
  `docs/audit/text_vs_code/{official,pax}/*.md` (table `| key | verdict | text clause | code (file:line) | note |`,
  key like `` `action_cards:abs` ``), summary `docs/audit/text_vs_code/SUMMARY.md`.
  Counts: official 721 match / 4 mismatch / 1 missing / 312 unclear; PAX 705 / 10 / 2 / 486.
- Why rows were `unclear` (`docs/audit/text_vs_code/SUMMARY.md` section 6, lines ~91-120): rulings-only packets
  (objectives, Keleres) with no card text and no code; constants printed but the consuming call cut
  (`ObjectiveLogic(...)`, `add_setup_technologies(...)`); helper bodies between registration and effect not quoted
  (`_structure_options`, `_variants`, `obj()`, `_specialty_techs`); legendary/flip units only present as a constant
  in a set; explores and attachments without text or code; shard headers counting the group, not the file;
  mojibake in notes (no UTF-8 declaration).
- Generator today: `src/audit/text_vs_code.py` (882 lines): `collect` `:591`, `_component_code` `:318`,
  `_block` `:294`, `_inline_hits` `:381`, `_render_entry` `:690`, `_chunk` `:750`, `render_group` `:768`,
  `write_packets` `:804`, CLI `main` `:839` (`--content`), limits `PACKET_LIMIT` `:78`, `SOURCE_LIMIT` `:80`,
  `INLINE_LIMIT` `:82`, instructions `REVIEW_INSTRUCTIONS` `:91`. Universe: `compliance_sweep` components
  (`universe` `:259`), user-excluded components `assets/excluded_components.json` stay out.
- Tests: `tests/test_text_vs_code.py` (8 tests) - keep them green, the v1 output must not change.
- Signals the v2 packets must make decidable (SUMMARY section 5): PAX public objective thresholds
  (`src/core/objective_progress.py:62-72` vs PAX card text), `technologies:ffac2` variant gate in PAX
  (`src/core/hooks/factions/saar.py:179`), `units:absol_naaz_mech_space` (`src/core/hooks/factions/naaz.py:410-411`).

## Steps

1. `src/audit/text_vs_code.py` - new mode `--v2` (v1 stays the default and byte-identical):
   - **Selection**: parse the v1 result tables; select keys whose verdict is `unclear` in either set, plus the keys
     whose official and PAX verdicts disagree while the component is identical. Drop rulings-only duplicate rows
     (a key is reviewed once, with its ruling sections attached). A component identical in official and PAX is
     reviewed once (official block, note "also in PAX"); a PAX-changed one shows both texts.
   - **One block per component**, never split across files: card text (asset) and PAX text if changed; its ruling
     sections; registration lines; the effect body; the form/inputs body; every helper it calls inside `src/core/`
     followed transitively to depth 2 (`--depth`, default 2), each body quoted once per block; every module
     constant it reads, printed with its value AND the full call that consumes it (whole `ObjectiveLogic(...)`
     call, whole `add_setup_technologies(...)` call); for flip/legendary units, the function that uses the set
     membership; for objectives, the objective text + its logic entry; for explores/attachments, text + resolver.
   - **Header**: UTF-8 declared, per-file block count, the v2 instructions (below).
   - **Instructions v2** (replace `REVIEW_INSTRUCTIONS` only in v2): every verdict cites evidence - `match` quotes
     the deciding code line, `mismatch` quotes text clause and code line, `missing` quotes the clause; `unclear` is
     allowed only with `need: <symbol or file:line>`; numbers must match exactly; ASCII quotes; one table
     `| key | verdict | text clause | code (file:line) | note |`.
   - Output `fuzz_reports/text_vs_code_v2/<content>/<group>.md` + `index.json` (git-ignored, like v1);
     `--limit` overrides `PACKET_LIMIT` per file.
   - `--keys <file>`: build packets only for the listed keys (for a follow-up pass on `need:` rows).
2. `tests/test_text_vs_code.py` - new cases: selection picks a v1 `unclear` key and skips a v1 `match` key (fixture
   result files in `tmp_path`); an `ObjectiveLogic` constant is printed with its full consuming call; a helper body
   at depth 2 is quoted and a depth-3 one is not; a block is never split across two files; the header declares
   UTF-8; v1 output unchanged (existing tests).

## Done when

- `uv run python -m src.audit.text_vs_code --v2 --content all` writes the narrowed packets; `index.json` lists how
  many components were selected (expected well under 798) and why (`unclear` / `conflict`).
- The three SUMMARY section 5 signals appear in a packet with the code that decides them.
- New tests green; Anti-vacuity: disabling helper following fails the depth test.

## QA

```bash
uv run python -m src.audit.text_vs_code --v2 --content all
uv run python -m src.audit.text_vs_code --content all
uv run pytest -q tests/test_text_vs_code.py
uv run ruff check src/audit/text_vs_code.py tests/test_text_vs_code.py
uv run mypy src/audit/text_vs_code.py tests/test_text_vs_code.py
```

## Out of scope

- Running the review (T-0328), the results parser and summary (T-0327), any game code, `docs/audit/text_vs_code/**`
  (v1 results stay as they are).

## Result

- Changed files: `src/audit/text_vs_code.py` (v2 mode: `parse_v1_results`, `read_keys_file`,
  `select_v2_keys`, `build_core_index`, `_enclosing_blocks`, `_sibling_ids`, `_expand_helpers`,
  `collect_v2_items`, `render_v2_group`, `write_packets_v2`, CLI `--v2` / `--keys` / `--depth` /
  `--limit`), `tests/test_text_vs_code.py` (8 new tests). v1 code paths untouched (diff is
  additions plus the `Iterable` import and the CLI branch taken only with `--v2`/`--keys`).
- Selection: v1 tables parsed per content set (official/PAX files, `*_rulings.md` skipped, first
  verdict per key). Selected when `unclear` in either set, or official/PAX verdicts disagree on an
  identical-text component (`conflict`). Identical components appear once (official block, "also in
  PAX"); changed ones show both texts. One block per component; helpers followed to depth 2
  (default), each body once; inline mentions quoted as full consuming segments (dict entries such
  as the whole `ObjectiveLogic(...)` call, statements, enclosing functions) plus same-file users
  of the consumed constant; sibling ids sharing a set literal contribute their code. Header
  declares UTF-8 and counts components in its own file.
- QA (all run this session):
  - `uv run python -m src.audit.text_vs_code --v2 --content all` -> `v2: 273 components selected
    (reasons: {'conflict': 155, 'unclear': 268}) in 189 packet files ->
    fuzz_reports/text_vs_code_v2` (official dir 201 components, pax dir 72; `index.json` lists
    `selected`, `reasons`, per-key `selections`, per-group files).
  - `uv run python -m src.audit.text_vs_code --content all` -> official 835 components / 81 files,
    PAX 855 / 99 files - same file counts as the v1 run behind SUMMARY (180 files), v1 unchanged.
  - `uv run pytest -q tests/test_text_vs_code.py` -> 16 passed.
  - `uv run ruff check src/audit/text_vs_code.py tests/test_text_vs_code.py` -> no issues.
  - `uv run mypy src/audit/text_vs_code.py tests/test_text_vs_code.py` -> no issues.
- SUMMARY section 5 signals present in the v2 packets:
  - PAX public objectives (`pax/public_objectives.md`, `become_legend` block): full
    `"become_legend": ObjectiveLogic(progress=_pax_legendary_or_anomaly,
    threshold=_TEXT_AMOUNT_THRESHOLD)` call, the `THRESHOLDS` entry, `_official_threshold` and
    `threshold_from_text` helper bodies.
  - `technologies:ffac2` (`pax/saar.md`): `floating_factory_two_home` quoted with
    `variant=variants.BLACK_SPECTRUM` on its registration line.
  - `units:absol_naaz_mech_space` (`official/naaz.md`): `FLIP_SIDE_UNIT_IDS` set,
    `resolve_unit_variant` membership test, and sibling `naaz_mech_space` code
    (`zgrav_eidolon` returns only the non-PAX id).
- Skipped: end-to-end `--keys` CLI run against the real output dir (it would overwrite the full
  `--content all` v2 packets); the `--keys` path is covered by unit tests through
  `read_keys_file` + `write_packets_v2(only_keys=...)`, and `--help` shows the flags.

### Anti-vacuity

- Disabled helper following only (early `return ()` in `_expand_helpers`, edited in place, then
  restored): `test_v2_helper_following_depth_two_not_three` FAILED -
  `assert 'def lvl1' in ''` (tests/test_text_vs_code.py:338).
- Restored: `uv run pytest -q tests/test_text_vs_code.py` -> 16 passed.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

- SHOULD_FIX (full-key registrations missed): the v2 builder now also merges
  `_inline_hits(<full key>)` beside the inherited bare-id hits (`collect` / v1 output unchanged),
  and module-level `Expr` call statements are enclosing segments, so a registration line is
  quoted whole. The 11 previously empty blocks now carry their deciding line:
  `technologies:md_base` / `md_c1` / `x89` / `x89_base`
  (`declare_superseded("technologies:md_base", "technologies:md_c1")`,
  `technologies_combat.py:49-50`), `units:argent_destroyer2`
  (`declare_core_rule`, `argent.py:416`), `units:l1z1x_dreadnought2`
  (`declare_data_driven`, `l1z1x.py:481` + BLACK_SPECTRUM variant `:483`),
  `leaders:redcreussagent/commander/hero` (`declare_superseded`, `crimson.py:503-505`),
  `abilities:coalescence` (`declare_core_rule`, `titans.py:93`), `explores:ion`
  (`declare_data_driven("explores:ion", ...)`). Grep for "No code block could be collected" in
  `fuzz_reports/text_vs_code_v2` now returns 0 (was 11).
- Regenerated counts: selected still 273 (reasons identical: unclear 268, conflict 155);
  packet files 189 -> 191 (blocks grew). `index.json` regenerated consistently.
- Nits: header prints the actual `--depth` (`_v2_header`/`render_v2_group` take `depth`,
  threaded from `write_packets_v2`); rulings skip now matches any `*_rulings*.md` stem
  (`"*_rulings" in stem`, covers `_rulings_2` shards - selection unchanged, see counts);
  anti-vacuity line ref corrected above (now :338 after attempt-2 test edits); split test
  strengthened - every rendered entry must appear whole exactly once across the split files,
  and the header is asserted to print the passed depth (3).
- New test: `test_v2_full_key_registration_line_is_collected` (real
  `declare_superseded("technologies:md_base", ...)` line reached through `_inline_hits(key)` +
  enclosing segment, and through `collect_v2_items` with an entry carrying no inline hits).
- Anti-vacuity (attempt 2): removed only the full-key merge (`*_inline_hits(key)`) in place ->
  `test_v2_full_key_registration_line_is_collected` FAILED at
  `assert any(expected in block.source for block in items[0].blocks)` (tests/test_text_vs_code.py:459);
  restored -> green.
- QA (all run this session):
  - `uv run python -m src.audit.text_vs_code --v2 --content all` -> `v2: 273 components selected
    (reasons: {'conflict': 155, 'unclear': 268}) in 191 packet files`.
  - `uv run python -m src.audit.text_vs_code --content all` -> official 835 / 81 files, PAX
    855 / 99 files (identical to attempt 1); `git status` clean for `docs/audit/text_vs_code/**`.
  - `uv run pytest -q tests/test_text_vs_code.py` -> 17 passed.
  - `uv run ruff check src/audit/text_vs_code.py tests/test_text_vs_code.py` -> no issues.
  - `uv run mypy src/audit/text_vs_code.py tests/test_text_vs_code.py` -> no issues.
- Nits left: none. Status stays `review`.
