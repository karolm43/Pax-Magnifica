---
id: T-0689
title: Discordant Stars ability, breakthrough and promissory-note lore rewritten from scratch (Opus + humanizer)
status: done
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

## Result

Changed files:
- `frontend/src/entities/lore/dsCardLore.ts`: all 162 string values in `promissoryNote` (37), `breakthrough`
  (34) and `ability` (91) rewritten. Diff hunks fall only inside those three maps (lines 124-160, 243-276,
  281-371); keys, trailing comments and structure are unchanged (the patch script asserts the
  `"id": "...", // comment` shape on every line it rewrites, plus no em/en dashes, `--`, curly quotes or "Bayari").
- `docs/audit/2026-12-17/lore/T-0689.md` (new): kept ids (none, with the reason), method, whole-map
  openings read, 8 before -> after pairs.

Names: Mortheus hero is Bayan (`dspnmort`); `mortheusbt` and `facsimile` no longer name anyone, which removes
the "Bayari" typo. No new named people, worlds or institutions; Bentor redacted blocks untouched.

QA (light, per orchestrator: a CPU screenshot sweep is running), run in `frontend/`:
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint src/entities/lore`: exit 0.
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed (`dsCardLore.test.ts` 5/5).

Skipped: backend QA (frontend-only lore strings). Anti-vacuity: not applicable, since this is a content
rewrite with no behaviour change and the guard test only checks presence and lookup.

Open questions: none. Blind review (T-0688 protocol) is the orchestrator's next step.

### Attempt 2

Blind round 1: ours 14/20 clean, official 4/10. The main problem was a set-level template, mostly in
`ability`: a habit statement that named the faction, then a short deflating closer.
- About 80 entries (mostly `ability`, plus 12 breakthroughs and 5 notes) were rewritten into single moments:
  speech, scene, document or overheard order. Most no longer name the faction, and the endings vary.
- All six flagged entries are fixed (`desperados`, `collateralized_loans`, `cloaked_fleets`,
  `plausible_deniability`, `ghotibt`, `treasure_hunters`).
- Reflex "three" and triads are gone. "three" stays only where it is the point (`rule_of_two`, `kortalibt`, `voidsailors`).
- Audit note `docs/audit/2026-12-17/lore/T-0689.md` has a new `## Attempt 2` section.
- No new names; every name was checked against `dsFactionLore.ts` or the DS card names (Erasure Corps, Bannerhalls).
- Only string values in the three maps changed; the diff is still 162/162 lines.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/entities/lore` exit 0;
`npx vitest --run src/entities/lore` 6 files, 36 tests passed. Anti-vacuity: not applicable (text-only).

### Attempt 3

Blind round 2: ours 15/20 clean, official 6/10. This is the last rework round. About 30 entries changed; every
entry the round judged clean was kept.
- All five flagged entries are fixed: `mirvedabt`, `treasure_hunters`, `conspirators`, `information_brokers`,
  `orbital_foundries`.
- The "quoted question, the <role> asked, witty deflection" entries were recast as scenes.
- "Envoy" now appears only in the three Edyn entries.
- "before ..." closers were cut.
- About 18 entries moved from dry wit to cold command, zeal, dread, warmth or black political comedy.
- Only `teeming` and `black_markets` keep an all-caps document header.
- Details are in the audit note under `## Attempt 3`.
- Diff is still 162/162 lines, all inside the three maps.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/entities/lore` exit 0;
`npx vitest --run src/entities/lore` 6 files, 36 tests passed. Anti-vacuity: not applicable (text-only).
