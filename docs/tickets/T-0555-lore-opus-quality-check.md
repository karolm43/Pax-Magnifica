---
id: T-0555
title: Opus quality check of the card lore after the humanizer pass
status: done
owner: orchestrator
scope: frontend
created: 2026-12-14
---

## Goal

After the Muse Ember pass (T-0554) and the new Discordant Stars lore (T-0553), one Opus worker with the `humanizer`
skill reads every flagged entry, every DS entry and a random 10 % sample of the rest, fixes what is still weak, and
writes a short verdict, so the card lore is consistently good.

## Context

- User decision 2026-12-14: Muse Ember first, then Opus checks.
- Inputs: `docs/audit/2026-12-14/LORE_REVIEW.md` (flagged ids, from T-0554) and all six lore files of T-0554
  (`frontend/src/entities/lore/{cardLore,paxLore,factionLore,factionVoiceLines,chronicleLore,battleLore}.ts`); DS
  entries `d100-d123` + their planets (T-0553). Official texts stay untouched (user decision 2026-12-14), as in T-0554.
- Worker: `scribe` with `model` `claude-agent/opus#medium` (user decision 2026-12-14 for this lore check only; the
  "no Opus review" rule in `docs/tickets/README.md` is about code review). Loads `humanizer` first.
- Same edit rules as T-0554 (ids, comments, length, no rules / numbers / invented canon).

## Steps

1. Orchestrator builds the list: flagged ids + DS ids + a seeded 10 % random sample of the other entries (write the
   seed and the list into `docs/audit/2026-12-14/LORE_REVIEW.md`).
2. Opus `scribe` reviews the list, edits in place, adds a verdict section to `docs/audit/2026-12-14/LORE_REVIEW.md`
   (fixed count, recurring problems seen in the Ember pass, ids it would send back).
3. If the sample shows a recurring problem in more than 10 % of entries, the orchestrator reports it to the director
   instead of re-running everything on Opus.

## Done when

- Every flagged and DS entry checked; verdict written; QA green; diff shows only string values.

## QA

```bash
uv run pytest -q tests/test_gen_lore_template.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities/lore src/domains/chronicle src/domains/battle
```

## Out of scope

- Official texts; tutorial / What's new copy; code; re-running the whole pass on Opus.

## Result

- Review list (step 1, done on the orchestrator's behalf): seed `20261214`, 10 % per file of the non-official,
  non-flagged entries (175: 71 card, 2 PAX, 1 faction, 51 voice, 30 chronicle, 20 battle), plus every flagged id,
  the T-0554 reviewer nits and all 51 DS entries. Title, batch table B1-B9 and `## T-0555 review list` added to
  `docs/audit/2026-12-14/LORE_REVIEW.md`; existing batch sections kept as they were.
- Opus `scribe` with the `humanizer` skill changed 53 strings (string values only, ids / comments / placeholders
  unchanged): `battleLore.ts` 19 (all `{L}'s {typesL}` possessives and `{typesL}` verb agreement, sentences opening on
  a lowercase placeholder, the pyrrhic and skirmish wording), `chronicleLore.ts` 16 (`{detail}` twice, invented
  counts, the `{Ae}` appositive in score.5 / speaker.5, eight relative-clause epithets incl. titans / muaat),
  `factionVoiceLines.ts` 3 (yssaril threat#2, nomad plead#1, xxcha thanks#2; Naalu block untouched), `factionLore.ts`
  1 (keleresa), `cardLore.ts` 14 (4 sample entries, 10 DS repetition fixes). Official texts not edited.
- `## T-0555 verdict` in the review file. **More than 10 % of the sample:** 43 of 60 `{Ae}` chronicle templates put a
  verb straight after the epithet (7 of the 30 sampled chronicle templates, 23 %), and a string-only fix can't cover
  both the epithet and the bare-name fallback, so it needs a logic change or a 43-template rewrite (for the director).
  Borderline at 10 %: ground battle "any" templates that assume the attacker won. Annihilation classification is a
  logic issue. The verdict also lists each near-official / official-derived text with its asset path and the words
  that differ, so the user can decide (five faction lores are transcription errors; letnev / hacan are older official
  lore, not errors).
- QA: `tests/test_gen_lore_template.py` 6 passed after `gen_lore_template.py --pax --write` (`docs/PAX_LORE_AUDIT.md`
  1 lore cell for `deep_space`; `paxLore.ts` byte-identical); `tsc` clean; vitest lore / chronicle / battle 470 passed.
  Not committed.
