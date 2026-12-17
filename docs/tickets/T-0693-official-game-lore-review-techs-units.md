---
id: T-0693
title: Official-game lore we wrote for technologies and units reviewed, failures rewritten (Opus + humanizer)
status: open
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In an official game, the captions we wrote for technologies (generic and faction) and units (generic, faction
units, flagships, mechs) read like printed TI4 flavour - the thing seen in use. Good entries stay; weak ones are
rewritten.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` read in full first. Block LORE-1, user request 2026-12-17.
- **Scope** - `frontend/src/entities/lore/cardLore.ts`, provenance `ours`, component class `official` /
  `unknown`, kinds `technology` (~95) and `unit` (~92):
  `uv run python scripts/lore_provenance.py --file cardLore --kind technology --provenance ours --json`
  (same for `unit`). Variant-component entries belong to T-0691; leave them.
- **Review, then rewrite.** The director's sample: Gravity Drive ("Space folded ten kilometers ahead...") is the
  bar; Sling Relay, Destroyer II and several flagships are long, adjective-heavy single sentences that describe
  rather than show. Rewrite every failure; keep passes.
- Facts: component texts in `assets/data/**`, faction lore in `frontend/src/entities/lore/factionLore.ts`
  (read only). Read the T-0692 entries of the same faction first so a faction keeps one voice.
- Guards and reviewer: as in T-0692 (string values only; reviewer not Opus, 25 rewritten + 5 kept, checklist,
  flags only).
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.

## Steps

1. `frontend/src/entities/lore/cardLore.ts` - review and rewrite the in-scope `technology` entries (generic
   first, then faction by faction).
2. Same for `unit` (generic units, then faction units, flagships, mechs).
3. Whole-kind read for repeated openers / closers / shapes; fix.
4. `+docs/audit/2026-12-17/lore/T-0693.md` - verdict table, 8 before -> after pairs.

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

- Every other kind and lore file (T-0691, T-0692, T-0694, T-0695, T-0688..T-0690).
