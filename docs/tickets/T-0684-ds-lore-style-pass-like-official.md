---
id: T-0684
title: Discordant Stars lore style pass - forms, lengths and voices like the official card lore (quotes, aphorisms, transmissions)
status: done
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

## Result

Changed files: `frontend/src/entities/lore/dsCardLore.ts` (full style pass: ability,
breakthrough and promissoryNote rewritten entry by entry; leader form-conversion pass with
facts kept, including `gheminaherolord` / `kolumecommander` first-person fixes; technology
compressed toward one sentence with quote and document/spec lines added for the machine
factions Mirveda, Roh'Dhna, Bentor and Zelian; unit / feature / attachment short-coda
closers merged or lengthened) and this ticket. Keys, ids and trailing component comments
unchanged; `dsCardLore.test.ts` untouched and green.

Re-measured DS profile (same throwaway scratchpad script as the audit, run before and
after; before: 0% direct speech and 0% short entries in every rewritten kind, uniform
30-55 word entries):

| Kind | Words avg (range) | Direct speech | One-sentence | Short (<=18w) | Short closer (multi) |
|---|---|---|---|---|---|
| leader (n=103) | 28.2 (12-37) | 48% | 31% | 19% | 4/71 = 6% |
| technology (n=68) | 28.0 (13-35) | 15% | 60% | 12% | 1/27 = 4% |
| promissoryNote (n=37) | 30.4 (14-40) | 19% | 43% | 14% | 1/21 = 5% |
| ability (n=91) | 25.3 (11-32) | 25% | 69% | 14% | 1/28 = 4% |
| breakthrough (n=34) | 30.4 (14-40) | 21% | 50% | 15% | 0/17 = 0% |
| unit (n=93) | 24.4 (11-38) | 10% | 97% | 17% | 0/3 = 0% |
| feature (n=4) | 27.8 (20-35) | 0% | 100% | 0% | 0/0 |
| attachment (n=17) | 24.2 (17-33) | 6% | 100% | 6% | 0/0 |

Against the guide: leader speech 48% (target 40-50%), technology one-sentence 60% and
speech 15%, promissoryNote spoken terms 19% with the rest handover scenes plus sealed
writ / work-order documents, ability speech 25% (rest aphorism/ethos and vignette, machine
documents for Mirveda/Roh'Dhna/Bentor/Zelian), breakthrough speech 21% plus documents.
Known residuals: leader range 12-37 is narrower than the official 8-62 (average and the
20-45 aim are met); ability one-sentence 69% sits above the official 55% (guide asks for
one sentence preferred); unit/feature/attachment closers were merged into single sentences,
so their short-closer share is 0% against the official ~17-22% rather than deferred codas;
one promissory entry is 14 words against the 15-word floor.

Forbidden-pattern counts (whole DS file, scratchpad scans): count words
(one-ten, ordinals, every/both/half/single) = 0, except the copied component name
"Synchronicity the Sixth" in `kolumebt`; "call(s)/called" = 0; first person outside
quotes = 0 true hits (raw hits are only "mine worlds" and the Roman numeral I inside
copied unit names such as Trade Port I); digits only inside copied proper names
(`X-12`, `205643a`, `mk4`) = 3 entries; invented speaker names/places = 0 (speakers are
the component subject, unnamed roles, or people named in that faction's
`DS_FACTION_LORE` block incl. `quoteAuthor`); Bentor `redacted` blocks not revealed;
em/en dashes in lore text = 0.

QA (run in `frontend/` this session): `npx tsc --noEmit -p tsconfig.app.json` - no errors;
`npx eslint src/entities/lore` - no issues; `npx vitest --run src/entities/lore` - 6 files,
36 tests passed (`dsCardLore.test.ts` 5/5 green unchanged, coverage identical).
Skipped: none of the ticket QA commands. No backend QA (lore display text only).

### Anti-vacuity

This ticket names no new automated test and changes no behaviour (display prose only;
lookup and coverage code untouched), so the revert-and-fail check does not apply in its
usual form. The style criteria are instead proven by the before/after measurement above:
the same script that measured 0% direct speech, 0% short entries and uniform lengths on
the pre-pass file measures the in-target profiles on the rewritten file; reverting
`dsCardLore.ts` would restore the failing profile exactly. The unchanged
`dsCardLore.test.ts` staying green proves the rewrite did not alter keys or coverage.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed in `dsCardLore.ts` only (humanizer reloaded; keys,
facts, speaker rules and Bentor redaction unchanged). Re-measured with the same scratchpad
script family extended for shapes, tags, slogans and documents:

1. **Quote shapes** (106 quoted entries; shapes classified as quote-only = entry is one
   quoted span with no outside text, colon = quote after a colon lead-in, scene-first =
   narration before the first quote, split = quote, tag, quote again, quote-first-tag =
   quote then tag/narration): quote-only 18 (17%), colon 25 (24%), scene-first 22 (21%),
   split 19 (18%), quote-first-tag 22 (21%) - no shape above 24%. Tag verbs outside quotes
   in quoted entries: 61 total, "said" 2 (3% <= 30% target); palette declared 12, told 8,
   murmured 7, warned 5, whispered 5, shouted 4, signaled 3, ordered 3, answered 2, asked 2,
   laughed 2, added 2, replied/hissed/insisted/transmitted 1 each. Quotes of <=5 words:
   0/106 (0%, was 42) - slogan fragments expanded into full orders, boasts, warnings and
   confessions (e.g. `kortaliagent`, `kjalengardagent`, `lizhoagent` are now quote-only
   full utterances; `lanefircommander`, `gledgecommander`, `mortheuscommander` use colon
   lead-ins; `dihmohnagent`, `kyroagent`, `tnelisagent` put the scene first).
2. **Documents**: 19 document entries remain, all caps throughout (caps header plus
   `\n`-separated caps lines in the document's own voice, no normal-case narration after):
   Bentor 4 (`bentoragent`, `dsbentg`, `bentorbt`, `secret_maps`), Mirveda 5
   (`mirvedahero`, `dspnmirv`, `dsmirvr`, `mirvedabt`, `mirveda_flagship`), Roh'Dhna 7
   (`rohdhnacommander`, `dspnrohd`, `dsrohdws`, `dsrohdy`, `rohdhnabt`, `industrious`,
   `rohdhna_mech`), Zelian 3 (`zelianhero`, `zelianbt`, `obsessive_designs`). The two
   non-machine documents were converted to narration: `dskhracr` (Khrask) and
   `cymiae_flagship` (Savages).
3. **Grammar**: whole-file scan for headline-ese; articles, possessives and prepositions
   restored throughout (reviewer examples fixed: `conspirators` rewritten with no
   "gavel-free", `secret_maps` is a complete caps Bentor ledger, `ruthless`, `facsimile`,
   `dspnkort`, `cymiaebt`, and `kjalengardbt` now reads "Singers never rest" inside a
   fuller scene-first quote). `-free` compounds in the file: 0.
4. **unit/feature/attachment sentences**: unit single-sentence 66% (multi 32, short closer
   6/32 = 19%), feature 75% (multi 1, short closer 0/1), attachment 71% (multi 5, short
   closer 1/5 = 20%); combined single 67%, combined multi short closers 7/38 = 18% - splits
   are natural second sentences, not wry codas (e.g. `augers_mech`, `kortali_mech`).
5. **Count words**: `once`/`twice`/`many`/`each` = 0 occurrences in the file (the 12 listed
   uses in `cymiaehero`, `khraskcommander`, `nokaragent`, `dspncymi`, `dsbenty`,
   `kolleccbt`, `nivynbt`, `secret_maps`, `projection_of_power`, `cybernetic_madness`,
   `ruthless`, `scour` all rephrased). Broader count-word scan of lore text remains 0
   except the copied proper name "Synchronicity the Sixth"; call/calls/called/calling = 0.

Lengths after trimming the fuller quotes back into the Attempt 1 ranges (same script):
leader 30.5 words (12-43), speech 48%, one-sentence 23%, short 9%, short closer 9%;
technology 28.2 (13-35), 15%, 59%, 12%, 21%; promissoryNote 31.1 (14-40), 19%, 30%, 11%, 15%;
ability 26.9 (9-32), 25%, 40%, 10%, 22%; breakthrough 32.8 (16-44), 21%, 24%, 12%, 15%;
unit 26.4 (11-46), 10%, 66%, 13%, 19%; feature 28.2 (20-35), 0%, 75%, 0%, 0/1;
attachment 25.7 (17-36), 6%, 71%, 6%, 20%. Residuals: leader/ability short shares are
9-10% rather than ~15% (fuller quotes and restored grammar lengthened the shortest
entries), ability one-sentence 40% vs official 55%, one promissory entry is 14 words.

QA (run in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` - no errors;
`npx eslint src/entities/lore` - no issues; `npx vitest --run src/entities/lore` -
6 files, 36 tests passed (`dsCardLore.test.ts` green unchanged). Anti-vacuity: as in
Attempt 1, no new automated test is named for this prose-only pass; the re-measured
counts above are the before/after evidence (before: 101/106 quote-first-tag, said 79/97
tags, 42 slogan quotes, 21 mixed-case documents, 97-100% single-sentence units).


Orchestrator: attempt 2 reviewer APPROVE (own re-measurement), QA green (vitest lore 36, tsc/eslint clean). Residual NITs: all 19 documents share one 2-line shape; tail-echo second sentences in veldyrtaxhaven, kjalengard_carrier, encryptionkey, kolume_mech; kjalengardbt word order; lizhohero quote addressed to the Empress while attributed to the court.
