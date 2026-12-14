---
id: T-0553
title: Lore for the 24 Discordant Stars map tiles and their 27 planets in cardLore.ts (humanizer)
status: done
owner: scribe
scope: frontend
created: 2026-12-14
---

## Goal

Every Discordant Stars map tile (`d100-d123`) and every planet on them has a short lore text in the card lore file,
written in the voice of the existing TI4 lore and run through the `humanizer` skill, so the planet cards and system
tooltips in a PAX game never show an empty lore slot.

## Context

- User decision 2026-12-14: check whether these tiles have lore; where missing, add it to the cards lore file, written
  with the `humanizer` skill.
- Fact (explore 2026-12-14): none of the 24 tiles or 27 planets has a `cardLore` entry or an asset `flavourText`.
- File: `frontend/src/entities/lore/cardLore.ts` - header `:1-8` (user-edited, one line per card
  `"id": "text", // Name`, `scripts/gen_lore_template.py` adds slots and never overwrites); `system` map `:964-1195`,
  `planet` map `:1198-1358`. Lookup `frontend/src/entities/lore/lookupLore.ts:45-88`.
- Names / facts per planet: `assets/planets/<id>.json` (name, traits, legendary name for the 5 legendaries) and
  `assets/systems/d1xx.json` (name, anomalies, wormholes). Lore must not state rules or numbers and must not invent
  canon factions; Uncharted Space / Discordant Stars flavour, frontier space, ruins, salvage is fine.
- Style reference: existing entries in the same maps (length 1-3 sentences, English).
- Load the `humanizer` skill before writing and apply it to every new text.

## Steps

1. `frontend/src/entities/lore/cardLore.ts` - add `system` entries `d100`..`d123` and `planet` entries for the 27
   planets (ids from the system files' `planets`), each with its `// Name` comment, sorted like the neighbours.
2. Run the `humanizer` skill over the new texts and keep its result.
3. If `scripts/gen_lore_template.py` would now report these ids as missing slots, confirm it reports none.

## Done when

- 24 system + 27 planet entries exist, no empty string; `tests/test_gen_lore_template.py` and the lore vitest suites
  green.

## QA

```bash
uv run pytest -q tests/test_gen_lore_template.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities/lore
```

## Out of scope

- Editing existing entries (T-0554, T-0555); DS faction lore; asset `flavourText`.


## Result

Added lore for all 24 Discordant Stars tiles (`d100`-`d123`) and their 27 planets in
`frontend/src/entities/lore/cardLore.ts` (insertions only, sorted by name like the neighbouring
entries, two sentences each, no rules or numbers stated). Planet names, types and the five
legendary names (Silence, Echo, Tarrock, Prism, Domna) come from `assets/planets/<id>.json`;
tile names, wormholes and anomalies come from `assets/systems/d1xx.json`. All new texts were
run through the `humanizer` skill.

QA: `uv run pytest -q tests/test_gen_lore_template.py` (6 passed);
`npx tsc --noEmit -p tsconfig.app.json` (clean); `npx vitest --run src/entities/lore`
(24 passed). `scripts/gen_lore_template.py --check` parses all 51 new entries with text, so
none is a missing slot; it prints the generic not-used warning for each, because its official
`_used` set excludes the `uncharted_space` source (written texts are kept on `--write`).
Full pytest suite not run, per instructions.
