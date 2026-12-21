---
id: T-0860
title: Faction emblem above the VP count in the player deck row is visually centred
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The round faction emblem above the big VP number in the player panel seat column looks centred in that column for
every faction.

## Context

- User report 2026-12-21 with screenshot (Saar): "niewycentrowane ikony frakcji"; user clarified: the emblem above "0".
- `frontend/src/domains/player/components/deck/PlayerDeckRow.tsx:120-122` plain `<img className={styles.sig}>`;
  `PlayerDeck.module.css:156-176` `.seat` grid `justify-items: center`, `:261-266` `.sig` 32x32 `object-fit: contain`.
  The box is centred, so the glyph is off-centre inside the source image (`getFactionImage`,
  `usePlayerCardComputedData.ts:13-17`). Elsewhere the game uses `CircularFactionIcon` - reuse the same component if it
  solves it ("same game object = same component", AGENTS.md).
- Watermark `.seat::before` (`:178-190`) is fine.
- Check several factions (official + PAX + DS) - the fix must not be per-faction CSS.

## Steps

1. Baseline shots of the seat column for ~6 factions.
2. Make the emblem visually centred (designer's choice of approach).
3. Update tests if markup changes.
4. After shots in `## Result`.

## Done when

- Emblem centred for all checked factions; tsc, eslint, vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player/components/deck
npx vitest --run src/domains/player/components/deck
```

## Out of scope

- Faction image assets, the rest of the player row.
