---
id: T-0692
title: Official-game lore we wrote for faction cards (abilities, breakthroughs, promissory notes, leaders) reviewed, failures rewritten (Opus + humanizer)
status: open
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In an official (non-PAX) game, the captions we wrote for faction abilities, breakthroughs, promissory notes and
the few leaders without printed flavour read like printed TI4 flavour. Good entries stay; weak ones are
rewritten; printed flavour is never touched.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` (T-0687) read in full first. Block LORE-1, user request 2026-12-17 ("in the official game,
  review what we added and let me know").
- **Scope** - `frontend/src/entities/lore/cardLore.ts`, entries with provenance `ours` and component class
  `official` (or `unknown` when the id is an official faction component), kinds `ability` (~73),
  `breakthrough` (~31), `promissoryNote` (~49), `leader` (~6):
  `uv run python scripts/lore_provenance.py --file cardLore --kind <kind> --provenance ours --json`.
  Entries flagged `edited_published` (an id with printed flavour whose text differs - T-0559 restored most of
  them) are **listed in the report, not rewritten**: the user decided 2026-12-14 that official texts stay.
- **Review, then rewrite.** This text is better than the DS file (the director's sample found strong ones:
  Imperia (Mahact), Fealty Uplink, Amalgamation, Sever) but uneven (long two-scene notes such as Fires of the
  Gashlai, résumé-voice abilities). Rewrite every entry that fails the guide checklist; keep the rest.
- Facts: the component text in `assets/data/**` and the faction lore in
  `frontend/src/entities/lore/factionLore.ts` (read only). Named people and places only from those.
- Guards: `frontend/src/entities/lore/lookupLore.test.ts` and the other lore tests; keys, trailing comments and
  structure unchanged; string values only.
- Reviewer: Opus in a fresh session, blind test as defined in T-0688 Context (~15 rewritten + ~5 kept entries
  + ~10 official leader / action-card entries, shuffled, unlabelled).
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.

## Steps

1. Faction by faction: read the faction's printed leader flavour (provenance `official`) first so its voice
   carries; then review and rewrite the in-scope entries in `frontend/src/entities/lore/cardLore.ts`.
2. Whole-kind read of each kind for repeated openers / closers / shapes; fix.
3. `+docs/audit/2026-12-17/lore/T-0692.md` - verdict table (id | kept / rewritten | one-line reason), the
   `edited_published` list, 8 before -> after pairs.

## Done when

- Every in-scope entry passes the guide checklist; printed (`official` / `variant`) entries unchanged
  (script counts identical before and after).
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

- Technologies and units (T-0693); agendas, objectives, relics, explorations and the rest (T-0694); systems and
  planets (T-0695); `paxLore.ts`, `dsCardLore.ts`, `factionLore.ts`, voice lines, chronicle, battle lore.
