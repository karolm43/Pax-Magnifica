---
id: T-0555
title: Opus quality check of the card lore after the humanizer pass
status: open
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
