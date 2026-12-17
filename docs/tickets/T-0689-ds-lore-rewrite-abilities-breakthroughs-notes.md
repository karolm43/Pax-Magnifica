---
id: T-0689
title: Discordant Stars ability, breakthrough and promissory-note lore rewritten from scratch (Opus + humanizer)
status: open
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

DS faction abilities, breakthroughs and promissory notes show a caption that feels like the faction rather than
a description of it: an ethos line, a handover scene, an overheard order - written in the voice the official
cards use, never a rules paraphrase.

## Context

- **Name (user 2026-12-17):** the Mortheus hero is **Bayan**, never "Bayari" (current `dspnmort`, `mortheusbt`
  use the typo).

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` (T-0687) read in full first; its section for these kinds (printed TI4 has no flavour on
  them, the guide names the official form each one borrows) is the brief. Block LORE-1, user request
  2026-12-17: rewrite freely, throw out what is bad.
- File: `frontend/src/entities/lore/dsCardLore.ts` maps `ability` (lines 280-374 today, ~91 entries),
  `breakthrough` (242-279, ~34) and `promissoryNote` (123-163, ~37). Trailing comments name the component and
  faction.
- Facts: DS asset texts (`assets/data/**` items with `source: "ds"` / `blue_reverie` for the reworks; abilities
  and breakthroughs live in the faction / breakthrough asset files - find them with
  `uv run python scripts/lore_provenance.py --file dsCardLore --kind ability --json`, which reports each id's
  component source) and the faction's entry in `frontend/src/entities/lore/dsFactionLore.ts` (read only; the
  only source of named people and places). Bentor `redacted` blocks stay unrevealed.
- The leaders were rewritten in T-0688; read the faction's three leader entries before writing its ability /
  breakthrough / note so the faction keeps one voice and the texts do not repeat each other.
- No quotas (see T-0688 Context); judge by reading next to the guide's model entries and our good official-game
  entries it cites.
- Guard: `frontend/src/entities/lore/dsCardLore.test.ts`; keys, trailing comments and structure unchanged.
- Reviewer: Opus in a fresh session, blind test as defined in T-0688 Context (~20 rewritten entries across the
  three maps + ~10 official entries, shuffled, unlabelled). Starts only after the user's T-0688 checkpoint.

## Steps

1. Faction by faction: ability(ies), breakthrough, promissory note(s) rewritten in
   `frontend/src/entities/lore/dsCardLore.ts` (keep an old value only if it passes the whole checklist).
2. Whole-map read of each of the three maps for repeated openers / closers / sentence shapes; fix.
3. `+docs/audit/2026-12-17/lore/T-0689.md` - kept ids with one-line reasons, 8 before -> after pairs.

## Done when

- Every entry in the three maps passes the guide checklist on the writer's read and the reviewer's sample.
- `dsCardLore.test.ts` green; diff shows string values only in those three maps.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- `leader`, `technology`, `unit`, `feature`, `attachment` maps; other lore files; lookup / coverage code.
