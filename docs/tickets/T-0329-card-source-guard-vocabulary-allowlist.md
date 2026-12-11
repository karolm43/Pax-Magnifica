---
id: T-0329
title: Source-leak guard - allow generic vocabulary words once by alias, not file by file
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

The source-leak guard from T-0319 keeps catching real homebrew card references, but stops failing every time a new
file uses an ordinary word that happens to be the alias of a disabled homebrew card ("invasion", "breakthrough",
"reinforcements", "audit"). Today every such file needs its own allowlist entry, so the guard turned red as soon as
a new audit module mentioned the `audit` folder - workers learn to paste allowlist lines instead of fixing leaks.

## Context

- Director review of `667db77a` (T-0319), 2026-12-11: `src/audit/card_sources.py:57-~660` `ALLOWED` holds ~150
  `(path, alias)` entries; 135 of them are four generic words: `breakthrough` 60, `invasion` 41, `reinforcements` 27,
  `audit` 7 (they collide with disabled-deck aliases). The rest are real special cases (chronicle keys
  `tactical_retreat`, absence assertions `unchart_space`, `bsp_special_session`, `war_machinell`, faction / planet
  ids in other frontend mirrors such as `syndicate`, a JSDoc word).
- Proof of the friction: with the T-0326/T-0327 work in the tree, `tests/test_card_source_guard.py::
  test_no_disabled_action_card_alias_outside_assets` fails on `src/audit/text_vs_code.py:77 audit` and
  `tests/test_text_vs_code_results.py:16 audit` - neither is a card reference.
- Functions: `legal_ids` `:664`, `disabled_only_action_card_ids` `:699`, `find_leaks` `:782`; tests
  `tests/test_card_source_guard.py` (4 tests incl. `test_allowlist_is_not_stale`).
- T-0320 edits the same file (removes the `actionCards.ts` exclusion) - this ticket starts after T-0320 is committed.

## Steps

1. `src/audit/card_sources.py` - new `VOCABULARY: dict[str, str]` (alias -> reason) for the generic words
   (`breakthrough`, `invasion`, `reinforcements`, `audit`; add another only if it is ordinary game/UI vocabulary
   used in 3+ files); `find_leaks` skips those aliases everywhere; remove their per-file `ALLOWED` entries. Keep
   per-file `ALLOWED` only for the special cases. Module docstring states the rule: a vocabulary word is allowed by
   alias, a card-like id only per file with a reason.
2. `tests/test_card_source_guard.py` - `test_vocabulary_is_not_stale` (every `VOCABULARY` word is still a
   disabled-only alias, else the entry is useless); `test_vocabulary_words_are_not_card_like` (no `VOCABULARY` key
   contains a digit or a deck suffix such as `_acd2`, `_ds`, `2`); the planted-leak test still finds `bounty`.

## Done when

- `ALLOWED` shrinks to the special cases (around 15 entries); `tests/test_card_source_guard.py` green on the tree
  including the T-0326/T-0327 files without adding any per-file entry for them.
- Anti-vacuity: removing `audit` from `VOCABULARY` makes the guard fail on the audit module again.

## QA

```bash
uv run pytest -q tests/test_card_source_guard.py tests/test_web_data.py
uv run ruff check src/audit/card_sources.py tests/test_card_source_guard.py
uv run mypy src/audit/card_sources.py tests/test_card_source_guard.py
```

## Out of scope

- Other mirrors in `frontend/src/entities/data/` (faction / planet ids from homebrew stay per-file special cases),
  `assets/**`, any game code.

## Result

- Changed: `src/audit/card_sources.py`, `tests/test_card_source_guard.py` (+ this ticket). No commits.
- `VOCABULARY` (alias -> reason), skipped by `find_leaks` everywhere (`disabled_only_action_card_ids() - VOCABULARY.keys()`):
  - `audit` — "'audit' directory / sweep vocabulary, not an action-card reference"
  - `breakthrough` — "breakthrough component-kind vocabulary, not an action-card reference"
  - `invasion` — "invasion step/event vocabulary, not an action-card reference"
  - `reinforcements` — "reinforcements token-origin vocabulary, not an action-card reference"
  - No other word added: the only other >=3-file alias is `syndicate` (5 files), but it is a frontend-mirror
    faction id, explicitly a per-file special case in this ticket's Out of scope; all other remaining aliases
    occur in <=2 files. Module docstring states the rule: a vocabulary word is allowed once by alias, a
    card-like id only per file in `ALLOWED`, each with a reason.
- `ALLOWED` before: 152 entries (breakthrough 60, invasion 41, reinforcements 27, audit 7, other 17).
  `ALLOWED` after: 17 entries — chronicle keys (`betrayal` x2, `tactical_retreat` x2), absence assertions
  (`unchart_space`, `bsp_special_session`, `war_machinell` x2 incl. lore mirror), frontend mirror ids
  (`syndicate` x5, `silence` x2, `contagion`), JSDoc word (`pivot`). All 135 vocabulary per-file entries removed.
- Tests added: `test_vocabulary_is_not_stale` (every `VOCABULARY` word still a disabled-only alias),
  `test_vocabulary_words_are_not_card_like` (no digit, no `_acd`/`_ds`/`_pax`/`_bsp`/`_<digit>` deck suffix).
  Existing planted-leak test unchanged and still finds `bounty` in Python and TSX fixtures.

### Anti-vacuity

- Removing `audit` from `VOCABULARY` (edit tool) made `test_no_disabled_action_card_alias_outside_assets`
  FAIL at `tests/test_card_source_guard.py:39`, listing e.g. `src/audit/text_vs_code.py:77 audit`,
  `tests/test_text_vs_code_results.py:16 audit`, `src/audit/action_card_windows.py:57 audit`,
  `src/config.py:68 audit` (12 occurrences). Restored; green run below.
- Temporarily adding `bogus_acd2` to `VOCABULARY` made both new tests FAIL
  (`test_vocabulary_is_not_stale` at line 58 and `test_vocabulary_words_are_not_card_like` at line 72,
  each `assert not ['bogus_acd2']`). Removed; green run below.

### QA

- `uv run pytest -q tests/test_card_source_guard.py tests/test_web_data.py` — 70 passed in 13.10s.
  The whole-tree guard is green on the current tree including the T-0326/T-0327 files
  (`src/audit/text_vs_code.py`, `tests/test_text_vs_code_results.py`) with no per-file entry for them.
- `uv run ruff check src/audit/card_sources.py tests/test_card_source_guard.py` — No issues found.
- `uv run mypy src/audit/card_sources.py tests/test_card_source_guard.py` — No issues found.
- Skipped: none of the ticket QA. `src/audit/gate.py` (parallel T-0321 lane) also consumes
  `find_leaks` minus `ALLOWED`; not run (out of ticket QA, parallel lane) — vocabulary words are now
  absent from `find_leaks` itself, so its row-A filter is unaffected.
- Open questions: none.
