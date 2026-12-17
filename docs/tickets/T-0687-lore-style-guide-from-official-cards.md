---
id: T-0687
title: Lore style guide distilled from the published TI4 card flavour (leaders, action cards, relics, explorations)
status: done
owner: scribe
scope: docs
created: 2026-12-17
---

## Goal

One document, `docs/LORE_STYLE.md`, says how TI4 card flavour is written - learned by reading every published
official flavour text, not by counting words - and how to write lore for the kinds the printed game leaves
blank (technologies, abilities, notes, units, agendas, objectives, planets, systems, tokens). Every later lore
ticket (T-0688..T-0695) writes and reviews against it.

## Context

- **Writer: `scribe` on Opus** - the orchestrator passes `model: "claude-agent/opus#high"`. Load the `humanizer`
  skill before writing. User request 2026-12-17 ("the official cards have these captions and they are cool; ours
  are not the same; first build that writing style"). Block LORE-1, freeze exception.
- **Why the last pass failed (director review 2026-12-17).** T-0684 steered the DS lore with quotas (direct-speech
  share, word ranges, shape percentages) and its reviewer re-measured the quotas. The numbers hit target and
  the prose got worse. This guide must contain **no quotas, percentages or word targets**; it teaches judgement
  through examples and a per-entry checklist. Verbatim failures from `frontend/src/entities/lore/dsCardLore.ts`
  to analyse in the anti-pattern section (quote them, say what is wrong, show the fix):
  - proper-noun stuffing, two sentences that circle one trait: `freesystemscommander`, `khraskcommander`,
    `kortalihero`, `mortheushero`;
  - the same idea said twice in one entry: `nokaragent`, `khraskagent`, `olradinagent`;
  - a character reciting their own personality ("I breed transformation the way gardeners breed orchards, and
    I stay serene among symptoms outsiders find horrifying"): `kyroagent`, `lizhoagent`, `kortaliagent`,
    `kjalengardagent`, `nokarhero`;
  - the "X the way Y" simile tic: `gledgecommander`, `gledgeagent`, `rohdhnaagent`, `kjalengardcommander`;
  - broken grammar / headline-ese: `olradincommander` ("apologised never"), `rohdhnahero`, `mirvedacommander`;
  - fake attribution ("the court says of her"): `lizhohero`.
- **Corpus.** Run `uv run python scripts/lore_provenance.py --provenance official --json` (T-0686) and read
  **every** official entry: leaders (~91), action cards (~139), relics (~23), explorations (~43), plus the
  Thunder's Edge galactic events (`assets/data/galactic_events/te_galactic_events.json`). Then skim the
  `variant` published texts (Black Spectrum, Absol, DS action cards) as a second tier - some are good
  (`bsp_prophetstears`), some are not; say which and why. Seeds worth studying, not a limit:
  `winnuagent` (scene, then the punchline in dialogue), `muaathero`, `crimsoncommander` (one concrete odd
  detail: "not one, but nine Xxcha ships"), `obsidiancommander` / `firmamentcommander` (one-line motto),
  `yinagent`, relics `heartofixth`, `thesilverflame`, `shard`, `codex`, `bookoflatvinia`, `neuraloop`.
- **Kinds the printed game leaves blank** (all ours today, per T-0686): technology, ability, breakthrough,
  promissoryNote, unit, agenda, publicObjective, secretObjective, plot, attachment, feature, system, planet,
  DS tokens. For each, name the official form it borrows (e.g. technology -> the action-card "moment of use";
  promissory note -> a handover scene or the giver's line; planet -> the exploration-card voice) and give two
  model entries written by you in that voice, plus one of our current entries that already works (the director
  saw good ones: `cardLore.ts` Gravity Drive, Imperia (Mahact), Fealty Uplink, Political Censure).
- **Facts.** Lore never contradicts the card effect and never restates it in rules words. For DS factions the
  facts come from `frontend/src/entities/lore/dsFactionLore.ts` (the user's curated faction lore and quotes -
  read only) and the DS asset texts; for official factions from `frontend/src/entities/lore/factionLore.ts`.
  Named people: use those the faction lore names; unnamed roles ("the deck chief") are always fine; do not
  invent new named leaders, worlds or institutions. Bentor `redacted` blocks stay unrevealed.
- **User decision 2026-12-17 (during execution; overrides "makes the mechanic felt" in step 2.1).** Card lore
  does not have to tell what the card does. A line that shows the galaxy, the faction or a person and has
  nothing to do with the mechanic is fully acceptable; printed flavour often sits beside the effect, not on
  top of it. Lore may hint at or show the mechanic when that reads well, obliquely; it is a free choice, never
  a rule. The aim is wide variety across cards (forms, voices, lengths, angles) so neighbouring cards never
  sound like one template; still no quotas or percentages. The only hard limit is that lore never contradicts
  the effect. The system/planet guidance covers official, Discordant Stars (`ds`) and Uncharted Space
  (`uncharted_space`, e.g. `assets/systems/d104.json`, `d118.json`, `d119.json`) tiles and planets. The user
  reads the guide before any further lore ticket runs.
- Format facts the writers need (keep them, they are not style quotas): one entry per line, `\"` and `\n`
  escapes, `*...*` italics allowed, document/transmission entries are rare and only for machine voices.
- Index: `docs/README.md` (one row in the documentation table).
- Reviewer: Opus in a fresh session (README exception, user decision 2026-12-17): checks that every official
  example is quoted verbatim from the corpus, that no quota or metric crept in, and that the checklist can be
  answered by reading a single entry.

## Steps

1. Read the corpus above in full; take notes in the scratchpad, not in the repo.
2. `+docs/LORE_STYLE.md` (English), sections in this order:
   1. What card flavour is for (one moment of the galaxy that makes the mechanic felt; never a rules
      paraphrase, never a character sheet).
   2. The official voice: concrete nouns, one telling detail, dry wit, understatement, the punchline in the last
      line of dialogue, named recurring cast used sparingly; how official lines open and how they end.
   3. The forms, each with 2-4 verbatim official examples and one sentence on why it works: scene + punchline
      dialogue, overheard single line, in-medias-res action, motto / epitaph, log or transmission, aside from a
      named observer.
   4. Per kind (published kinds first, then the blank kinds): which forms fit, what the entry should make the
      reader see, typical pitfalls, two model entries.
   5. Anti-patterns with the verbatim DS failures listed in Context, each with the reason and a rewritten fix.
   6. The per-entry checklist (8-12 yes/no questions a writer and a reviewer both answer by reading one entry,
      e.g. "Could this line sit on a printed card next to `winnuagent` without standing out?", "Is there one
      thing I can picture?", "Does any sentence repeat another?", "Would a person say this aloud?",
      "Is every proper noun earning its place?"). No numeric thresholds.
   7. Process for rewrite tickets: read the faction / component facts -> write -> read aloud -> run the
      humanizer pass -> cut what survives only as decoration -> compare against two official neighbours.
      Rewrite freely; keeping a bad entry because it exists is the failure mode.
3. `docs/README.md` - one row pointing to `docs/LORE_STYLE.md`.
4. `## Result`: list the official entries you found most instructive and a one-paragraph verdict on each of our
   lore files (`dsCardLore.ts`, `paxLore.ts`, `cardLore.ts` ours-by-kind) from a read of ~30 random entries
   each: rewrite from scratch / review entry by entry / mostly fine.

## Done when

- `docs/LORE_STYLE.md` exists with the seven sections, every official example quoted verbatim from the corpus,
  no percentage, quota or word-count target anywhere in it.
- The anti-pattern section covers every DS failure id listed in Context.
- `docs/README.md` links it.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run python scripts/lore_provenance.py
```

Manual: grep `docs/LORE_STYLE.md` for `%` and for digits followed by "words" - none expected.

## Out of scope

- Any lore file (no entry is rewritten here); `dsFactionLore.ts` and `factionLore.ts` are read-only sources;
  voice lines, chronicle and battle lore.

## Result

Files: `+docs/LORE_STYLE.md` (seven sections in the order of step 2, plus a field-note form and a "leader
dossier" note that the corpus needed), `docs/README.md` (one row in "Living documents"). No lore file touched.

Corpus read in full: the 299 `official` rows of `lore_provenance.py`, the 20 Thunder's Edge galactic events,
and the published `flavorText` of Black Spectrum, Absol and the Discordant Stars action cards. Every quoted
example in the guide (94 blockquotes: official, variant and the 20 DS failures) was checked by script against
the lore maps and `assets/data/**`; all match exactly, including `*italics*`, curly quotes and line breaks.
The user decision of 2026-12-17 (see Context) is applied in sections 1, 4, 5 and the checklist: lore may
ignore the mechanic, variety across neighbours is the stated aim, and checklist question 9 asks whether an
entry sounds like its neighbours. System and planet guidance covers official, `ds` and `uncharted_space` tiles.

Most instructive official entries: `winnuagent`, `letnevagent`, `coup` (punchline in the last spoken line);
`crimsoncommander` (one exact detail); `imp_rider`, `naazcommander`, `vfs1`, `mentakcommander` (dry
understatement); `yssarilcommander`, `ghostagent` (what is left out); `distinguished`, `keleresagent` (the
observer's aside); `decoy`, `deadly_plot`, `ghost_squad` (in medias res); `neuraloop`, `thesilverflame`,
`firmamentcommander` (inscriptions); `shard`, `prophetstears`, `exp2` (overheard line); `dv2`, `cm3`, `gamma`
(field note); `solcommander`, `ghost_ship` (flavour beside the effect); galactic events `hidden_agenda` and
`stellar_atomics`, with `age_fighters` as the official counter-example.

Verdicts (about 30 random entries each; `paxLore.ts` has 27, all read):

- `dsCardLore.ts`: **rewrite from scratch.** Nearly every sampled entry shows at least one anti-pattern from
  section 5: a second sentence restating the first (`ghemina_carrier`, `kortali_mech`), first-person
  personality recitals (`kyrohero`, `dihmohnhero`, `capital_fleet`), headline grammar (`dscheir`,
  `migrant_fleet`, `dsvadey`), noun stacking (`mortheusbt`). Worse than any single fault, the entries share one
  template ("<name> <verb>s over <place> while <people> <verb>"), so neighbours are indistinguishable. The DS
  token entries have the same doubling (`gledgebase`, `veldyrtaxhaven`, `wound`); `gledge_core` and
  `lizhotrap6` are the few worth keeping as a starting point.
- `paxLore.ts`: **review entry by entry; mostly fine.** Concrete, plain, a person and an object in most lines.
  Fix `absol_affirmation` and `absol_sites`, which restate the card's numbers in costume (writs per delegation,
  one for industrial and two for cultural). The agenda set leans on the same props (clerk, sealed docket or
  writ, the Speaker), so neighbours sound alike. `absol_syncretone`, `absol_plenaryorbital`,
  `absol_luxarchtreatise` and `absol_tyrantslament` replace published Absol flavour (`edited_published` in
  T-0686); Absol's own Syncretone line is stronger than ours, so decide per entry whether to restore.
- `cardLore.ts` (ours-by-kind): **review entry by entry; mostly fine.** Plain and concrete, rarely broken.
  Weak spots: technologies that explain the mechanism (`ps`, `pds2`), systems that describe two planets in two
  unrelated clauses (`72`, `d111`, `28`), objectives built on lists (`golden_age`, `infrastructure`), and
  sameness inside a kind (many systems open on freighters and lanes). 109 entries are empty strings, mostly
  hyperlane tiles; the Discordant Stars home systems (`d01` onward) have no entries at all.

Found while reading, for the director (no action taken here):

- `olradincommander` credits Knak Halfear with sabotaging the ore crushers; `dsFactionLore.ts` gives that to
  Typp Half-Ear. Recorded in section 5 of the guide.
- `dsFactionLore.ts` attributes the Mortheus quote to "Bayari, Deep Magenta" while the hero card in
  `assets/data/leaders/ds.json` is "Bayan" (title Deep Magenta). One of the two spellings is wrong; the user's
  curated file is read-only here.
- The `humanizer` skill's "Pax Magnifica Lore Mode" calls `cardLore.ts` agenda lines "official reference
  samples", but `lore_provenance.py` classifies every agenda entry as `ours`; the same section also gives a
  length range, which conflicts with this guide. Section 7 of the guide tells writers to ignore length
  figures; the skill itself needs a separate edit.

QA: `uv run pytest -q tests/test_tickets.py` 6 passed; `uv run python scripts/lore_provenance.py` runs and its
table is unchanged (no lore file touched). Manual grep of `docs/LORE_STYLE.md`: no `%`, no digit followed by "words"; the only "quota"
hit is the word "quotas" inside the verbatim `winnuagent` quote. Not run: frontend and backend suites (docs
only).

### Attempt 2

Reviewer CHANGES_REQUESTED, all items fixed in `docs/LORE_STYLE.md`:

- Section 2: dropped the numeric "one or two names per entry" norm (checklist question 6 covers proper nouns).
- Section 3: the scene form opens with "a few sentences of action", not a count.
- Section 4 models:
  - Archon's Gift no longer ends on a moral. Ceasefire now restricts only the giver and returns the card.
  - Trade Agreement fires once and goes home. Mutiny says "bet their careers", which fits both outcomes.
  - Nebula has the attacker fighting inside the cloud. Wellon no longer invents a mainframe.
  - The Core model no longer repeats "at dawn" from the `gledge_core` entry above it.
- Section 5 fixes:
  - `mortheushero`: one chosen ship per formation gets a twin, matching the card; the card note says the same.
  - `freesystemscommander`: ends on a gesture instead of a moral.
  - `rohdhnahero`: Dhna Mk4 became "itself", following `dsFactionLore.ts`. The user review below then replaced the
    whole line, which no longer names Mk4.
  - `lizhohero`: places fighters, not bombers.
- Section 6: the checklist intro says questions 7 and 10 need the card text and faction lore at hand and
  question 9 needs the neighbouring entries; the rest are answerable from the entry alone.

User review 2026-12-17 (scope widened to the "Pax Magnifica Lore Mode (TI4)" section of
`.agents/skills/humanizer/SKILL.md`):

- Tonal range: section 2 now names the registers the printed cards move between, each with a verbatim example:
  black political comedy (`hidden_agenda`), merchant irony (`ralnelagent`), cosmic dread (`bastionagent`, with
  `thesilverflame`), military coldness (`l1z1xcommander`), religious fanaticism (`yinagent`), plain human warmth
  (`deepwroughtcommander`). Section 1, section 4's preamble, checklist question 9 and process step 2 now name
  register alongside form, voice, length and angle.
- The models and fixes no longer lean on dry wit about debts and contracts. Rewritten into other registers:
  - Cold: Munitions Reserves.
  - Warmth: Archon's Gift, Trade Agreement, Negotiate Trade Routes.
  - Propaganda in the new signed form: Expand Borders.
  - Zeal: Become a Martyr.
  - Dread: Siphon, the empty system, `rohdhnahero` (the foundry wakes on its own).
  - Awe: `d01` Rhune.
  - Quiet industrial image: Wellon.
  - Grim memory: `olradincommander` (the refinery ledger page of "routine losses" from `dsFactionLore.ts`).
- Section 3 has a new form, "Quote with attribution", with `keleresagent` (" - Suffi An"), the galactic event
  `call_of_the_void` (" - Last log of Kel Zin, explorer") and the published DS `morale_boost_ds`. It says when a
  signed quote is the better choice and when a third-person scene is.
- Format footer: new entries use straight quotes only and no em dash, en dash or `--`. A spaced " - " is allowed
  only for an interrupted line, a pause or a signature, as printed (`crimsonhero`, `lucky`, `ghost_squad`,
  `keleresagent`). The curly quotes in the quoted `escape_clause` are published text and must not be copied.
  Process step 5 now sends writers to the skill's Lore Mode section instead of telling them to ignore its
  length figures.
- Humanizer Lore Mode: **not applied.** The edit tool's permission is denied for `.agents/skills/humanizer/SKILL.md`.
  The user chose to paste the replacement section themselves; it was handed over in the session report. It
  removes the length rule, replaces the agenda samples (ours, per T-0686) with verbatim `official` lines, and adds
  the exceptions in the audit below. `docs/LORE_STYLE.md` step 5 already points at it.

QA: the guide has 103 blockquotes of published or lore-file text. The quote check script matches the 100 that
carry an id line exactly. The other three are variant quotes introduced by prose (`morale_boost_ds`,
`bsp_special_session`, `absol_shardofthethrone2`); a second script checked those and the 28 fragments quoted in
the skill draft, and all match.
`uv run pytest -q tests/test_tickets.py` passed. Grep of `docs/LORE_STYLE.md` and of the skill draft: no `%`,
no digit followed by "words". The only curly quotes are inside the verbatim `escape_clause` example.

Reviewer NITs after approval (fixed): two of the three warmth models no longer use "children" (Archon's Gift,
Negotiate Trade Routes); the punctuation footer says the clause-joining " - " in `deepwroughtcommander` is not a
model; the Rhune model follows `dsFactionLore.ts` (rivers of light, local surface storms) instead of storms off
the Sylvari Veil; an overlong line in section 2 was re-wrapped; the QA count above and the §13 row of the audit
below were corrected.

### Humanizer audit

All of `.agents/skills/humanizer/SKILL.md` was read against `docs/LORE_STYLE.md` and the official corpus. Every
example below is verbatim. Resolution "exception" means the drafted Lore Mode section keeps the device and
says what the rule still catches.

| Rule | Risk to lore | Official example | Resolution |
| --- | --- | --- | --- |
| §1 "not X but Y; ... a clipped negative tail" | Cuts contrasts that carry an exact fact | `crimsoncommander`: "not one, but nine Xxcha ships" | Exception for fact-bearing or spoken contrasts |
| §2 "a row of fragments", "a sentence after an example, scene, or number that names what it showed" | Reads the deflating last beat and the closing line of dialogue as a closer; flattens shaken voices | `distinguished`: "Magmus hated everything about him."; `call_of_the_void`: "Not yet. Maybe not ever." | Exception; a moral or summary last line is still cut |
| §3 "X is the Y of Z", sayings that sound deep | Strips mottos and creeds | `thesilverflame`: "Shen're Ix Ianovar. The flame beyond time and space." | Exception for mottos, inscriptions, creeds |
| §4 "Here's the thing, The thing is" | Flags in-character run-ups | `counterstroke`: "That's the thing about loyalty - " | Exception in speech only; in medias res openers stated not to be staged |
| §5 Arguing with no one | Flags a character's concession and rhetorical question | `ghosthero`: "The Creuss have unsurpassed command of wormhole technology, true - but enough to warp the very bounds of space? Preposterous!" | Exception in speech |
| §6 Forced triads | Merges litanies and in-character lists | `neuraloop`: "Knowledge. Creation. Control. Have a wonderful day." | Exception (extends the old litany exception) |
| §7 Repeated openings | Low: chants repeat | `obsidianhero`: "Hollow minds, hollow means." | No change; §7 already allows repetition for rhythm |
| §8 "This includes spaced dashes" | Removes the printed interrupted-line and pause hyphen | `crimsonhero`: "I think they are Creuss. We - "; `ghost_squad`: "What they found - unfortunately for them - was Connor." | Exception for spaced " - " (interruption, pause, signature); em/en dashes, "--" stay banned in new text |
| §11 Passive voice and missing subjects | Rewrites edicts and logs into active prose | `lf1`: "All indigenous production facilities are placed under control of the occupational authorities until further notice." | Exception for edicts, logs, mottos |
| §12 word list ("enhance", "gate/gated/gating", "key") | Hits literal setting words | `naalucommander`: "radium crystal enhancements"; `gamma`: "a black gateway" | Exception for literal and setting uses and names |
| §13 / §17 / §23 ("a pivotal or crucial moment", "experts argue", "it is believed that") | Cuts in-world rumour and boasts | `yincommander`: "It is said that Omar's creation of the genetic spinner loom is the greatest breakthrough for the Brotherhood since Darien's first forbidden research centuries ago." | Exception for in-world rumour, report, boast; narrator inflation still cut |
| §16 Sales language ("rich (figurative)") | Cuts a character's pitch or a tyrant's promise | `mahactagent`: "the rich prosperity of the slave who serves under a generous master" | Exception in speech; still cut in narration, system and planet entries |
| §18 "represents" and similar verbs | Low | `deepwroughthero`: "But it represented a shift." | No exception; new lore should prefer plain verbs, printed text is never edited |
| §19 Bold as decoration | Low: the rule names bold, but a pass could strip italics too | `prophetstears`: "*I'm*"; `dv2`: "*Errasthua*" | Clarified: italics are not decoration |
| §21 Curly quotes ("*weak alone*") | Too lenient for new lore; would touch published text | `escape_clause` (published DS): "“What do you mean?”" | Published text untouched; new text banned outright |
| Voice: "Reference, technical, legal, and factual text stays neutral and plain" | Flattens dread, zeal and coldness | `yinagent`: "In Darien's name, we fight to the last!" | Exception: keep the register |
| When not to act: "Leave a watched phrase alone inside a quotation" | Would exempt the dialogue we write from review | n/a (affects our own entries) | Stated: our dialogue is our text, judged by whether a person would say it |
| How to work, step 2: "add a specific detail you know to be true" | Invites invented names and worlds | n/a | Details only from `assets/`, `factionLore.ts`, `dsFactionLore.ts` |
| Old Lore Mode: "1-3 sentences (typically 15-55 words)" | Pads mottos, trims scenes | `firmamentcommander`: "Resolute in the Firmament, the Black Flag flies."; `bastionagent` (several sentences) | Removed; length follows the guide, no trimming or padding to a length |
| Old Lore Mode: agenda lines labelled "Official reference samples" | Our own lines used as the baseline | n/a (provenance `ours`, T-0686) | Replaced by verbatim `official` lines (`imp_rider`, `coup`, `decoy`, `nanoforge`) |

Still apply in full: moralizing and summarizing last lines, filler and chat residue, narrator hedges, sales
language and inflated significance in narration, the §12 words in their figurative sense, vague association,
shallow -ing phrases, bold and headings, em/en dashes, "--" and curly quotes in new text.

Not solvable inside the Lore Mode section (left as is):

- The section sits at the end of the skill. Up top, the skill says §1 to §5 "justify an edit on one sighting"
  and that the rewrite "must not contain" dashes. An agent that applies those before it reaches Lore Mode will
  still flatten lore. Fixing that needs a pointer near the top of the skill, which is outside this ticket's scope.
- The frontmatter `description` advertises "one-line closers, staged openers, forced triads, dashes everywhere"
  as triggers. It does not change any rule, but it primes the same reading.
- Until the user pastes the drafted section, the live skill still carries the old length rule and the
  mislabelled agenda samples.
