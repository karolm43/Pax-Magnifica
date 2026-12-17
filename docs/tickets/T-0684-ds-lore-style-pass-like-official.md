---
id: T-0684
title: Discordant Stars lore style pass - forms, lengths and voices like the official card lore (quotes, aphorisms, transmissions)
status: open
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

The DS lore written in T-0679..T-0682 reads like the official card lore: a mix of direct speech, short aphorisms,
handover scenes and the occasional transmission excerpt, with the official spread of lengths - not one uniform
two-sentence vignette template.

## Context

- User request 2026-12-17: "check this lore against the style of the other official (not AI-written) component
  lore - mainly the style differences, sometimes also dialogues". Block DS-0, freeze exception.
- Style audit 2026-12-17 (reviewer, script-measured over `frontend/src/entities/lore/cardLore.ts` vs
  `frontend/src/entities/lore/dsCardLore.ts`):

  | Kind | Official words avg (range) / direct speech | DS words avg (range) / direct speech |
  |---|---|---|
  | leader | 32 (8-62) / 52% | 34 (25-42) / 0% |
  | technology | 27 (10-49) / 9%, 1 sentence in 62% | 35 (24-50) / 0% |
  | promissoryNote | 29 (12-47) / 16% | 40 (31-51) / 0% |
  | ability | 23 (9-43) / 19%, 1 sentence in 55% | 40 (30-54) / 0% |
  | breakthrough | 32 (12-44) / 19% | 43 (35-55) / 0% |

  DS gaps: zero direct speech; no short entries; uniform 2-3 sentences; one template (scene opener -> name + title
  appositive -> action -> wry closer); reported-speech tic ("X calls it", "the elders say") in 36% of abilities and
  29% of breakthroughs, twice leaking into first person outside quotes (`gheminaherolord`, `kolumecommander`); no
  document/transmission forms even for machine factions (Mirveda, Roh'Dhna, Bentor, Zelian); DS abilities enact
  the game effect where official abilities state an ethos.

## Style guide (follow exactly)

- **Form mix per kind:** leader - 40-50% direct speech (the leader or a named faction speaker), ~40% narration,
  ~10% aphorism/epitaph, <=5% document (machine factions only). technology - ~60% one-sentence functional image,
  ~15% operator/engineer quote, ~10% aphorism, ~10% spec/document line. promissoryNote - ~20% the giver's spoken
  terms, ~70% handover scene, 5-10% sealed writ/document. ability - ~25% spoken doctrine/command, ~40% present-tense
  aphorism/ethos, ~30% vignette, ~5% document. breakthrough - ~20% quote or inscription, ~10% document, ~70% narration.
- **Length:** leader 8-62 words (aim 20-45); technology 10-35 (one sentence preferred); promissoryNote 15-40;
  ability 9-32 (one sentence preferred); breakthrough 12-45. About 15% of every kind is short (8-18 words).
  Leaders 1-6 sentences; never force two.
- **Punctuation as in `cardLore.ts`:** quote-only entry `"..."` with no tag when the speaker is the card's subject;
  inline tag `"Behold," he said, "..."`; colon lead-in `Kuuasi then opened the Tribunal hail: "..."`; trailing
  `"\n - Name` at most once per faction; documents as ALL-CAPS header + colon, `\n`-separated lines, no quotes
  (`UNIT.MALLEON.QUERY: ...`); italics `*...*` sparingly.
- **Speakers:** a named speaker is the component's own subject (a leader may speak for themselves), an unnamed
  role ("the deck chief said"), or a person named in that faction's `DS_FACTION_LORE` entry
  (`frontend/src/entities/lore/dsFactionLore.ts`, incl. its `quoteAuthor`). Never invent named people or places;
  never reveal Bentor `redacted` blocks.
- **Avoid:** paraphrased attribution as a quote substitute; first person outside quotes; the name + title appositive
  in the first clause of every leader entry (withhold or delay the name in ~40%); abilities that act out the
  mechanic; uniform wry closers; semicolon-pair cadence; game terms, rules phrasing, numbers and count words (digits
  only inside proper names copied verbatim).

## Steps

1. ability, breakthrough, promissoryNote: full rewrite entry by entry against the mix and length targets.
2. leader: form-conversion pass - keep the facts, convert ~40-50% to direct speech / aphorism / epitaph, vary
   sentence count, drop the clause-one name + title appositive in about half; fix `gheminaherolord` and
   `kolumecommander` first person.
3. technology: compress toward one sentence, add the ~15% quote and ~10% document/spec lines; the long tail first
   (`dsaxisb`, `dsbentg`, `dsdihmy`, `dscheidn`, `dsdihmdn`, `dskolur`, `dsceldr`, `dsedyny`).
4. unit / feature / attachment (written by T-0682): check against the same guide and the official `unit` /
   `feature` / `attachment` maps. Carried-over reviewer SHOULD_FIX from T-0682: 33 of 36 multi-sentence DS entries
   (92%) end on a short coda sentence of <=10 words (median 9) vs 22% (median 13) in the official maps - the
   "scene -> action -> short wry closer" cadence (e.g. `dsCardLore.ts` around the T-0682 unit map lines 389, 406,
   475, 486). Bring the share of short closers down to the official level in every kind, not only these.
5. `## Result`: the measured table above re-run for DS after the pass (words avg/range, direct-speech share,
   one-sentence share, short-entry share per kind) and the forbidden-pattern counts (count words, "calls", first
   person outside quotes, invented names = 0).

## Done when

- Every kind's DS profile is within the targets above; zero forbidden patterns; facts unchanged in substance.
- `dsCardLore.test.ts` still green (coverage unchanged).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- `cardLore.ts`, `paxLore.ts`, `dsFactionLore.ts`; coverage or lookup code; DS action cards and relics.
