---
id: T-0697
title: DS leader lore - break up the "Name verb-ed ..." openings (T-0688 rework) + blind round + user checkpoint
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

Reading the Discordant Stars agents, commanders and heroes one after another in the Codex no longer feels like a
list of "<Name> did X" sentences: most entries open on speech, a scene or a document, as printed leader cards do,
and the leader enters later or by title.

## Context

- **Writer: `builder` on Opus** - orchestrator passes `model: "claude-agent/opus#medium"`; load the `humanizer`
  skill; read `docs/LORE_STYLE.md` in full, especially the new "Openings" passage (T-0696).
- File: `frontend/src/entities/lore/dsCardLore.ts`, `leader` map (rewritten in T-0688, `aee3fa56`). Measured:
  51/103 entries open on the leader's name, 12/103 on a quote (official: 15/90 and 35/90). These figures explain
  the problem; they are **not** a target (no quotas, T-0684 lesson).
- Scope is the opening. Rework the entries that open on the leader's name where another opening serves the moment
  better; keep the facts, the register and the good closers from T-0688. An entry that reads like a printed card
  with its name-first opening may stay. Names follow `dsFactionLore.ts` (Bayan, Krill Drakkon, Kenn Tucc, Typp
  Half-Ear); no new named people, worlds or institutions; Bentor `redacted` stays unrevealed.
- After the edits read the whole map top to bottom for new repeated shapes (every entry now opening on a quote is
  the same failure in a new form).
- Guard: `frontend/src/entities/lore/dsCardLore.test.ts`. Keys, trailing `// Name (Faction)` comments and map
  structure stay unchanged; only string values change.
- **Review (orchestrator):** the blind Opus procedure from T-0688 Context (20 of ours + 10 official leaders,
  seeded shuffle, reviewer reads only `docs/LORE_STYLE.md` + the list). Flagged entries of ours go back to the
  writer; one more round with a fresh sample if anything was flagged.
- **User checkpoint (user decision 2026-12-17):** after review and commit, the orchestrator STOPS and shows the
  user 10 entries (5 before -> after pairs from this ticket + 5 more). T-0689 and T-0691 start only after the
  user's go-ahead; the user's notes go into `docs/LORE_STYLE.md` (scribe) first.

## Steps

1. Read `docs/LORE_STYLE.md` and the official leader entries
   (`uv run python scripts/lore_provenance.py --file cardLore --kind leader --provenance official --ids`).
2. `frontend/src/entities/lore/dsCardLore.ts` `leader` map - rework the name-first openings faction by faction;
   humanizer pass per faction.
3. Whole-map read for openers and closers repeated across factions; fix.
4. `+docs/audit/2026-12-17/lore/T-0697.md` - the reworked ids, the ones left name-first with one line why, and
   8 before -> after pairs.

## Done when

- The whole `leader` map reads like a column of printed leader cards; the reviewer's sample flags none of ours
  for its opening.
- `dsCardLore.test.ts` green; `git diff` shows only string values inside the `leader` map.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Other maps in `dsCardLore.ts` (T-0689, T-0690); `cardLore.ts`, `paxLore.ts`, `factionLore.ts`,
  `dsFactionLore.ts`; `docs/LORE_STYLE.md` (T-0696, scribe).

## Result

Changed files:
- `frontend/src/entities/lore/dsCardLore.ts`: 44 string values in the `leader` map. Keys, `// Name (Faction)`
  comments and structure are unchanged. `git diff --numstat` gives 44/44, and the last hunk is at line 111, inside `leader`.
- `docs/audit/2026-12-17/lore/T-0697.md` (new): the reworked ids, 6 ids left name-first with a reason for each, and 8 before -> after pairs.

Process: first pass over the name-first openings, faction by faction. Then a whole-map read of the openings,
which found new repeats: runs of "The <noun>", three "The governor" openers and five `"...," Name told the X`
quote tags. A second pass fixed 10 entries; one of them, `kolleccagent`, went back to its original name-first text.
The map now opens on scenes, speech, documents, time hinges and objects. About 19 of 103 entries open on a quote.
That figure is a description, not a target. Names follow `dsFactionLore.ts`. No new people, worlds or
institutions were added. Bentor `redacted` is untouched.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0
- `npx eslint src/entities/lore`: exit 0
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed (including `dsCardLore.test.ts`, 5 tests)

### Anti-vacuity
Not applicable: these are content-only string edits with no behaviour change. The guard test checks structure, and structure is unchanged.

Skipped: backend QA, e2e and pytest (frontend content only; the orchestrator asked to skip them because a screenshot
sweep is running). The blind review is the orchestrator's job.

Open questions: none.

### Attempt 2

Blind round 1: ours 16/20 clean, official 3/10. Fixed the flagged entries and the map-wide templates: 15 more
`leader` values reworked (kyrohero, edyncommander, edynhero, augerscommander, cymiaehero, celdaurihero,
kjalengardagent, kjalengardcommander, gheminaherolady, rohdhnahero, gledgehero, olradincommander, edynagent,
nivyncommander, mykomentoriagent). Details are in `docs/audit/2026-12-17/lore/T-0697.md`, "Attempt 2". `Roh'Vhin Dhna mk4`
now follows `ds.json` / `dsCodex.ts`. The diff is now 47/47 lines, all inside `leader` (the last hunk is at line 111).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/entities/lore` exit 0;
`npx vitest --run src/entities/lore`: 6 files, 36 tests passed. Skipped: backend, e2e and pytest (same reason as above).

### Attempt 3

Blind round 2: ours 19/20 clean. Reworked 6 more `leader` values: axishero (flagged; setting clause and filler cut,
closing dialogue kept), axiscommander and mirvedaagent (trial-verdict template), kolumeagent and edynhero
(dusk/nightfall openers; cymiaeagent and vadenagent are the two left), and mykomentorihero (uncanny-aftermath closer). Details
are in the audit note, "Attempt 3". The diff is still 47/47 lines, all inside `leader`.

QA (frontend/): tsc exit 0; `npx eslint src/entities/lore` exit 0; `npx vitest --run src/entities/lore`: 6 files,
36 tests passed. Skipped: backend, e2e and pytest.
