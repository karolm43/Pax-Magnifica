---
id: T-0695
title: Official-game system and planet lore reviewed, failures rewritten; LORE-1 summary for the user (Opus + humanizer)
status: done
owner: builder
scope: mixed
created: 2026-12-17
---

## Goal

In an official game, the captions we wrote for systems and planets read like the exploration cards' voice - a
place seen by someone standing in it. The block closes with one summary the user can read in five minutes: what
the guide says, what was rewritten where, and the best before / after pairs.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` read in full first (planet / system section). Block LORE-1, user request 2026-12-17
  ("review what we added and let me know").
- **Scope** - `frontend/src/entities/lore/cardLore.ts`, provenance `ours`, component class `official` /
  `unknown`, kinds `system` (~146) and `planet` (~279):
  `uv run python scripts/lore_provenance.py --file cardLore --kind planet --provenance ours --json` (same for
  `system`). DS and other variant tiles / planets belong to T-0691.
- **Review, then rewrite.** Planet and system lines are short by nature; the common failure is the interchangeable
  postcard ("a lush world of rolling hills...") that could fit any planet. A planet line names one thing only
  that world has (trait, resource / influence profile, specialty, legendary status, home system owner - from
  `assets/data/**` and `assets/systems/**`). Rewrite failures; keep passes.
- Legendary planets and home systems: read the faction lore in `frontend/src/entities/lore/factionLore.ts`
  (read only) first.
- Guards and reviewer: as in T-0692.
- Summary inputs: `docs/LORE_STYLE.md`, `docs/audit/2026-12-17/lore/T-0688.md` .. `T-0694.md`.
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.
- **Carried over from T-0691 (blind round 3, orchestrator 2026-12-17):** flagged in `cardLore.ts`: `d22` (closer explains the
  gesture), `ogdun` (habit + dry closer naming the Queens), `solitude` (stock grandeur closer), kept `dalbootha` and
  `darien` (brochure field notes), and `aw1` in `paxLore.ts` (setting with no observer). Set-level in system/planet
  entries: 'still stands / kept on purpose' memorial lines, children as the emotional beat, habit + dry closer naming an
  authority, runs of place-possessive openings, echoes of the §4 Wellon / Rhune / Echo models.

## Steps

1. `frontend/src/entities/lore/cardLore.ts` - review and rewrite in-scope `system` then `planet` entries.
2. Whole-kind read for repeated openers / images; fix.
3. `+docs/audit/2026-12-17/lore/T-0695.md` - verdict table, 8 before -> after pairs.
4. `+docs/audit/2026-12-17/lore/SUMMARY.md` (English) - per ticket: entries reviewed / kept / rewritten / new;
   the `edited_published` ids found in T-0692 and T-0694 (left for a user decision); 12 best before -> after
   pairs across the block; anything the writers could not resolve (missing facts, unclear component).

## Done when

- Every in-scope entry passes the guide checklist; printed entries unchanged (script counts identical).
- `SUMMARY.md` covers T-0688..T-0695 with counts and pairs.
- Lore vitest green; diff in `cardLore.ts` shows string values only.

## QA

```bash
uv run python scripts/lore_provenance.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Every other kind and lore file; voice lines, chronicle and battle lore; `factionLore.ts`, `dsFactionLore.ts`.

## Result

Cancelled by the user 2026-12-19, not executed. The user rejected the LORE-1 rewrites of official-game lore
(T-0691..T-0693) and restored the older `cardLore.ts` entries by hand (commit `7091eadd`); system and planet
captions stay as the user curated them. Follow-ups: T-0723, T-0724. No files changed, no QA run.
