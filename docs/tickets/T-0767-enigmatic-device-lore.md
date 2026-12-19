---
id: T-0767
title: Enigmatic Device gets a lore line (user approves the text)
status: open
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

The Enigmatic Device (PoK fake relic) shows a lore line like every other relic.

## Context

- Backlog 2026-12-17 (T-0691): the only relic without lore.
- `frontend/src/entities/lore/cardLore.ts` - `relic` map starts `:833`, neighbour shape `:834-849`
  (`"dominusorb": "...", // Dominus Orb`); official `pok` card, so the entry goes here, not `paxLore.ts`.
- **`cardLore.ts` is user-curated (QUEUE LORE-1):** the user asked for this ticket (2026-12-19); the text needs
  the user's approval before commit. Style: `docs/LORE_STYLE.md`.
- Data: `frontend/src/entities/data/relics.ts:56-60` (no `flavourText`).

## Steps

1. Propose two candidate lines in `## Result` following `docs/LORE_STYLE.md`; the orchestrator shows them to
   the user and waits for the choice.
2. `frontend/src/entities/lore/cardLore.ts` - add only the chosen `"enigmaticdevice"` entry in the `relic` map.

## Done when

- The lore coverage test (if any, `rg -ln "cardLore|CARD_LORE" frontend/src --glob "*.test.*"`) passes; the user
  approved the text.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Every other lore entry in `cardLore.ts` / `paxLore.ts`.
