---
id: T-0687
title: Lore style guide distilled from the published TI4 card flavour (leaders, action cards, relics, explorations)
status: open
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
