---
id: T-0284
title: Text-vs-code review packets - one file per faction / card type with each card's text, its code and its tests
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

Prepare the material for a cheap overnight check "does each card do exactly what its text says". For every
implemented component we generate a packet entry: the card text (official or PAX), the Python code that implements
it, the tests that name it, and the rulings that apply. Grouped by faction and by card type so one reviewer reads
one packet. No verdicts here; T-0285 runs the review.

## Context

- Card text: catalog `src/core/components.py:80` `ComponentBase` (`texts` `:88`, `window` `:89`, `notes` `:90`),
  `ComponentCatalog.get` `:447`; reuse `src/audit/compliance_sweep.py:402` `_catalog_text()`. PAX texts come from
  the PAX content set (`assets/config/pax.json`, `src/core/variants.py:4-16,56`) - build packets for both
  official and PAX, like `compliance_sweep` does.
- Code: `src/core/rules_hooks.py` `effect_for(key)` `:1019`, `inputs_for` `:1004`, `all_hooks()` `:1236`
  (`Hook.covers` `:723`, `Hook.fn`), `covered_components(registry)` `:1336`. No audit records the implementing
  module today - get it with `inspect.getsourcefile` / `inspect.getsource` on the registered functions. Also list
  files where the id appears as a string literal in `src/core` (the sweep's `inline` bucket) with the matching
  lines, capped at 40 lines per component.
- Tests: `@covers` keys (`tests/factions/flow_harness.py:44`), `@ruling` ids (`tests/rulings.py:18-26`) -
  grep test functions naming the component, list `file::test_name` (names only, no bodies).
- Rulings: `docs/rules_tirules/F_<faction>.md`, `C_<type>.md`; PAX `docs/rules_pax/C_*.md`, `F_firmament.md`
  (one `##` per card). Include the matching `##` section text.
- Output: `fuzz_reports/text_vs_code/<content>/<group>.md` (git-ignored, regenerated). Groups: one per faction
  (abilities, leaders, faction techs, units, promissory notes, breakthroughs of that faction) and one per generic
  type (`action_cards`, `agendas`, `relics`, `technologies`, `explores`, `public_objectives`,
  `secret_objectives`, `promissory_notes` generic). Split a group above ~60 k characters into `<group>_2.md`...
- Pattern for a new audit module: `src/audit/compliance_sweep.py` (CLI, `collect()` `:801`).

## Steps

1. `+src/audit/text_vs_code.py` - `collect(content)` -> entries `{key, name, group, text, code: [(file, start_line,
   source)], inline: [(file, line, text)], tests: [...], rulings: str}`; `main()` with `--content official|pax|all`
   writing the packets plus `fuzz_reports/text_vs_code/index.json` (group -> files, component count).
   Components with no code at all are listed in the index as `no_code` and get no packet entry.
2. Each packet starts with a fixed header (the review instructions from T-0285 `## Context`, copied verbatim)
   so a reviewer needs nothing else.
3. `+tests/test_text_vs_code.py` - on a tiny fixture registry: a registered effect's source appears in its entry,
   grouping by faction works, size split works, PAX text differs from official where the catalog differs.

## Done when

- `uv run python -m src.audit.text_vs_code --content all` writes packets for both content sets in under ~2 min and
  prints group and component counts.
- Every component with code appears in exactly one packet.

## QA

```bash
uv run pytest -q tests/test_text_vs_code.py
uv run python -m src.audit.text_vs_code --content all
uv run ruff check src/audit/text_vs_code.py tests/test_text_vs_code.py
uv run mypy src/audit/text_vs_code.py tests/test_text_vs_code.py
```

## Out of scope

- Running the review (T-0285). Fixing any card.

## Result

Changed files:

- `+src/audit/text_vs_code.py` - `collect(content)` -> `Packets(entries, no_code)`; entries carry
  `key, name, group, text, code[(file, start_line, source, label)], inline[(file, line, text)], tests,
  rulings`. Code comes from the registered functions (`effect_for` / `inputs_for` / `preview_for` /
  `ability_for` / every hook of `all_hooks()` whose `hook_component_key` is the component), unwrapped
  through `inherit_official` combined effects and the `spend_forms` wrappers; inline mentions are the
  `src/core` string literals of the id (40 lines per component); tests are `@covers` keys, `@ruling` /
  `@pax_ruling` ids and test functions naming the key/id/name (60 refs max, names only); rulings are the
  matching `##` sections of `F_<faction>.md` / `C_<type>.md`, plus the PAX corpus in a PAX game.
  `main()` (`--content official|pax|all`) writes `fuzz_reports/text_vs_code/<official|pax>/<group>.md`
  (split at ~60 k chars into `<group>_2.md`..., unmatched sections in `<group>_rulings.md`) and
  `fuzz_reports/text_vs_code/index.json` (group -> files + component count, and `no_code`).
- `+tests/test_text_vs_code.py` - 8 tests on a tiny one-faction registry (Arborec bundle only) plus the
  two real content sets: registered source in its entry, source line points at a real line, grouping by
  faction / generic type, every component with code in exactly one packet (`no_code` disjoint),
  split keeps every entry once and repeats the header, PAX text differs where the catalog differs,
  review instructions equal the T-0285 quote verbatim.
- `fuzz_reports/` is git-ignored (`.gitignore:113`), so the regenerated packets are not committed.

QA (all run in this session):

```text
uv run pytest -q tests/test_text_vs_code.py                      -> 8 passed in 29.44s
uv run python -m src.audit.text_vs_code --content all            -> ~26 s (fresh run)
  official: 835 components with code in 81 packet files, 45 groups; 35 components with no code
  PAX 1.0:  855 components with code in 99 packet files, 45 groups; 32 components with no code
  Wrote fuzz_reports/text_vs_code/index.json
uv run ruff check src/audit/text_vs_code.py tests/test_text_vs_code.py -> All checks passed!
uv run mypy src/audit/text_vs_code.py tests/test_text_vs_code.py       -> Success: no issues found
```

Every command was re-run after the last code change (PAX rulings read before the tirules ones).

Packet counts: 45 groups per content set (one per faction, one per generic type). The rendered packets
were re-parsed for the "Done when" criterion: official 835 entries / 835 unique, PAX 855 / 855 unique,
0 duplicates, `no_code` disjoint from the entry keys (35 / 32 entries: agendas removed from the deck,
attachment stat cards, PAX-only unit upgrades with no official registration).

Skipped checks: none of the ticket's QA commands. The full backend suite was not run (out of scope);
`tests/test_tickets.py` was run for the ticket edit (green).

### Anti-vacuity

Production change disabled by editing `src/audit/text_vs_code.py`: `_component_code` returned `()` and
`_group` returned `category.value`.

```text
uv run pytest -q tests/test_text_vs_code.py -> F.F..... 2 failed, 6 passed
  test_registered_effect_source_appears_in_entry
    tests/test_text_vs_code.py:97: assert entry.code, "a registered hook must contribute its source"
    AssertionError: a registered hook must contribute its source / assert ()
  test_grouping_by_faction_and_type
    tests/test_text_vs_code.py:116: assert MITOSIS in {...for entry in groups["arborec"]}
    KeyError: 'arborec'
```

Both hunks restored (no `git stash` / `checkout` / `reset`), rerun: `8 passed in 34.65s`, then the full
QA above again green.


### Review (orchestrator)

reviewer: VERDICT APPROVE, NITs only (not fixed): module-level `tests.rulings` import in `src/audit`; `_CARD_FILES` / `_PLUMBING` / `_SKIPPED_HEADINGS` duplicate `tests/rulings.py` and `compliance_sweep.py`; `write_packets` does not clear stale `<group>_N.md`; packet header always says `--content all`; `_unmatched_sections` scans only `F_` files for faction groups; `-2` heading suffixes miss their tests; generic `agent` name form may mis-attach rulings; tests use live catalogs (~30 s). Orchestrator QA: pytest 8 passed, ruff and mypy clean.
