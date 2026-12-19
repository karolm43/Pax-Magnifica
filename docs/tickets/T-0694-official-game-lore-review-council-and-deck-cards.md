---
id: T-0694
title: Official-game lore we wrote for agendas, objectives, plots, relics, explorations, action cards, attachments and features reviewed, failures rewritten (Opus + humanizer)
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In an official game, the captions we wrote for agendas, public and secret objectives, plots, the relics /
explorations / action cards that have no printed flavour, attachments and features read like printed TI4
flavour. Good entries stay; weak ones are rewritten; printed flavour is never touched.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` read in full first. Block LORE-1, user request 2026-12-17.
- **Scope** - `frontend/src/entities/lore/cardLore.ts`, provenance `ours`, component class `official` /
  `unknown`, kinds `agenda` (~60), `publicObjective` (~40), `secretObjective` (~40), `plot` (~10), `relic`
  (~8), `exploration` (~36), `actionCard` (~4), `attachment` (~21), `feature` (~31):
  `uv run python scripts/lore_provenance.py --file cardLore --kind <kind> --provenance ours --json`.
  For `relic`, `exploration` and `actionCard` most entries are printed flavour; check every `ours` hit there:
  if it is an id with printed flavour (`edited_published`), list it and leave it (user decision 2026-12-14);
  a duplicate card copy (e.g. explore `*1`/`*2`/`*3` ids) may reuse a printed line from a sibling copy only if
  that copy's printed text is in the assets.
- **Review, then rewrite.** The director's sample: Political Censure ("His microphone clicked dead...") and
  Incentive Program are the bar; several agendas and objectives are long two-scene vignettes that explain the
  effect. Rewrite every failure; keep passes.
- Facts: card texts in `assets/data/**`; faction and Council lore in `frontend/src/entities/lore/factionLore.ts`
  (read only).
- Guards and reviewer: as in T-0692.
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.

## Steps

1. `frontend/src/entities/lore/cardLore.ts` - review and rewrite in-scope entries kind by kind in the order
   listed above.
2. Whole-kind read per kind for repeated openers / closers / shapes; fix.
3. `+docs/audit/2026-12-17/lore/T-0694.md` - verdict table, `edited_published` list, 8 before -> after pairs.

## Done when

- Every in-scope entry passes the guide checklist; printed entries unchanged (script counts identical).
- Lore vitest green; diff shows string values only.

## QA

```bash
uv run python scripts/lore_provenance.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Every other kind and lore file (T-0691..T-0693, T-0695, T-0688..T-0690).

## Result

Cancelled by the user 2026-12-19, not executed. The user rejected the LORE-1 rewrites of official-game lore
(T-0691..T-0693) and restored the older `cardLore.ts` entries by hand (commit `7091eadd`); no further bulk
review of official content. Follow-ups: T-0723 (style guide verdict), T-0724 (DS closers). No files changed,
no QA run.
