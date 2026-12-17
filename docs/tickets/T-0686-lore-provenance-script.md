---
id: T-0686
title: Lore provenance script - which lore entries are published card text and which we wrote
status: done
owner: builder
scope: mixed
created: 2026-12-17
---

## Goal

Every later lore ticket (T-0687..T-0695) needs one fixed answer to "may I touch this entry?". A small read-only
script tells, for each entry in our lore maps, whether the text is published card flavour (official TI4 or a
published variant such as Black Spectrum / Absol / Discordant Stars) or text we wrote ourselves, and which source
the component itself comes from. Published text is never rewritten; only our own text is.

## Context

- User request 2026-12-17: full lore sweep (block LORE-1, freeze exception). Director measurement 2026-12-17
  (normalised text match against asset flavour): in `cardLore.ts` only action cards (139), leaders (91),
  relics (23) and explorations (43) carry published text; every technology, ability, breakthrough, promissory
  note, unit, agenda, objective, plot, attachment, feature, system and planet entry is ours.
- Published flavour lives in `assets/data/**/*.json` items under `flavorText` **or** `flavourText` (leaders use
  `flavourText`, e.g. `assets/data/leaders/pok.json` `winnuagent`). Variant sources with published flavour:
  `black_spectrum` (action cards, explores, relics), `absol` (relics), `ds` (`assets/data/action_cards/uncharted_space.json`),
  `uncharted_space` (explores), `blue_reverie`.
- Official vs variant: import the canonical source list from `src/core/sources.py` (guards forbid a second copy
  of the list; read the module to find the right exported name). Do not hardcode source names.
- Lore maps (one entry per line, `"id": "text", // comment`, grouped in `const <kind>: LoreMap = {` blocks):
  `frontend/src/entities/lore/cardLore.ts`, `frontend/src/entities/lore/paxLore.ts`,
  `frontend/src/entities/lore/dsCardLore.ts` (check its block syntax; adapt the parser, do not edit the file).
  Escapes inside text: `\"`, `\n`. Markdown `*...*` and surrounding quotes appear in published text; normalise
  (lowercase, keep `[a-z0-9]` only) before comparing.
- Component source: the `source` of the asset item whose `id` (or `alias`) equals the lore key; scan
  `assets/data/**` and `assets/systems/**` (systems and planets). Unknown -> `unknown`.
- Existing parser to look at for reuse (do not change it): `scripts/gen_lore_template.py` (`_clean_flavour`).

## Steps

1. `+scripts/lore_provenance.py` - pure functions + CLI:
   - `published_index()` -> normalised flavour -> `"official" | "variant"`;
   - `component_sources()` -> id -> source;
   - `classify(file)` -> rows `{file, kind, id, name_comment, provenance: official|variant|ours, component_source, component_class: official|variant|unknown}`.
     An entry whose id has published flavour but whose text differs is `ours` with flag `edited_published: true`.
   - CLI: default prints a count table per file x kind x provenance; `--file cardLore|paxLore|dsCardLore`,
     `--kind <kind>`, `--provenance ours|official|variant`, `--component-class official|variant|unknown`,
     `--json` for machine output, `--ids` for one id per line. UTF-8 stdout (`sys.stdout.reconfigure`).
2. `+tests/test_lore_provenance.py` - synthetic case (tmp TS snippet + tmp asset JSON: official match, variant
   match, edited published, ours, escaped quote and `\n`) and two real-repo pins: `cardLore` `winnuagent` is
   `official`; at least one `dsCardLore` leader entry is `ours`.
3. Run the CLI summary and paste the count table into `## Result` (later tickets quote it).

## Done when

- The summary table lists every kind in the three files with official / variant / ours counts, and the
  `cardLore` counts match the director's measurement above within a few entries (differences explained).
- `tests/test_lore_provenance.py` green; the script never writes a file.

## QA

```bash
uv run pytest -q tests/test_lore_provenance.py
uv run ruff check scripts/lore_provenance.py tests/test_lore_provenance.py
uv run mypy scripts/lore_provenance.py tests/test_lore_provenance.py
uv run python scripts/lore_provenance.py
```

## Out of scope

- Any lore text or lore file; `scripts/gen_lore_template.py`; any guard wiring (this is a tool, not a guard).

## Result

Changed files: `+scripts/lore_provenance.py`, `+tests/test_lore_provenance.py`, this ticket.

Report: `classify` / `published_index` / `component_sources` are pure read-only helpers; the CLI prints the
`file x kind x provenance` table, filters on `--file`/`--kind`/`--provenance`/`--component-class`, and
`--json` / `--ids`. The script never writes a file.

CLI summary (`uv run python scripts/lore_provenance.py`):

```text
file         kind              official  variant     ours    total
cardLore     leader                  90        0        7       97
cardLore     agenda                   0        0       60       60
cardLore     promissoryNote           0        0       49       49
cardLore     publicObjective          0        0       40       40
cardLore     secretObjective          0        0       40       40
cardLore     technology               0        0       95       95
cardLore     breakthrough             0        0       31       31
cardLore     ability                  0        0       73       73
cardLore     attachment               0        0       21       21
cardLore     feature                  0        0       31       31
cardLore     unit                     0        0       92       92
cardLore     actionCard             137        0        6      143
cardLore     relic                   21        2        8       31
cardLore     exploration             43        0       37       80
cardLore     plot                     0        0       10       10
cardLore     system                   0        0      254      254
cardLore     planet                   0        0      187      187
paxLore      leader                   0        0        0        0
paxLore      agenda                   0        0       10       10
paxLore      promissoryNote           0        0        0        0
paxLore      publicObjective          0        0        0        0
paxLore      secretObjective          0        0        0        0
paxLore      technology               0        0        1        1
paxLore      breakthrough             0        0        0        0
paxLore      ability                  0        0        0        0
paxLore      attachment               0        0        0        0
paxLore      feature                  0        0        0        0
paxLore      unit                     0        0        2        2
paxLore      actionCard               1        0        0        1
paxLore      relic                    0        2        4        6
paxLore      exploration              7        0        0        7
paxLore      plot                     0        0        0        0
paxLore      system                   0        0        0        0
paxLore      planet                   0        0        0        0
dsCardLore   leader                   0        0      103      103
dsCardLore   agenda                   0        0        0        0
dsCardLore   promissoryNote           0        0       37       37
dsCardLore   publicObjective          0        0        0        0
dsCardLore   secretObjective          0        0        0        0
dsCardLore   technology               0        0       68       68
dsCardLore   breakthrough             0        0       34       34
dsCardLore   ability                  0        0       91       91
dsCardLore   attachment               0        0       17       17
dsCardLore   feature                  0        0        4        4
dsCardLore   unit                     0        0       93       93
dsCardLore   actionCard               0        0        0        0
dsCardLore   relic                    0        0        0        0
dsCardLore   exploration              0        0        0        0
dsCardLore   plot                     0        0        0        0
dsCardLore   system                   0        0        0        0
dsCardLore   planet                   0        0        0        0
```

Comparison with the director's `cardLore` measurement (action cards 139, leaders 91, relics 23,
explorations 43):

- Published totals here are action cards `137`, leaders `90`, relics `23` (`21` official + `2` variant),
  explorations `43`. Relics and explorations match; action cards are 2 lower and leaders 1 lower.
- The gap is exact-normalisation strictness: six action-card entries and seven leader entries have published
  flavour for their id but rewritten text, so they are `ours` with `edited_published: true` (among them
  `veto3`/`veto4` are wholly new texts, while some edits differ by a single word or typo; a looser count
  can read those as published).
- All other `cardLore` kinds are `ours`, matching the director: technologies, abilities, breakthroughs,
  promissory notes, units, agendas, objectives, plots, attachments, features, systems and planets.

QA:

- `uv run pytest -q tests/test_lore_provenance.py` -> 5 passed
- `uv run ruff check scripts/lore_provenance.py tests/test_lore_provenance.py` -> No issues found
- `uv run mypy scripts/lore_provenance.py tests/test_lore_provenance.py` -> No issues found (strict)
- `uv run python scripts/lore_provenance.py` -> table above

Skipped: none.

### Anti-vacuity

- Temporarily forced `provenance = "ours"` in `classify`; `test_synthetic_classification` failed at
  `tests/test_lore_provenance.py:88` (`assert 'ours' == 'official'`), `test_real_card_lore_winnuagent_is_official`
  at line 147, and `test_cli_filters_json_and_table` at line 165 (`assert payload`, empty). Restored ->
  5 passed.
- Temporarily forced `edited = False`; `test_synthetic_classification` failed at
  `tests/test_lore_provenance.py:102` (`assert edited["edited_published"] is True`). Restored -> 5 passed.
