---
id: T-0148
title: Animations - the 18 remaining faction and relic signatures (parked)
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each component below gets an animation that plays where and when its effect happens. Parked by the user since 2026-12-11; this
one ticket replaces T-0148..T-0152 (queue clean-up, user decision 2026-12-23).

| Component | What the user said (P1 = the designer proposes the look) |
|---|---|
| Dark Pact, Blood Pact (Empyrean notes) | a simple animation on the note in hand, reuse `PromissoryNote` |
| I.I.H.Q. Modernization (`keleresbt`) | P1 |
| Gravleash Maneuvers (`letnevbt`) | P1 |
| Starlancer (Mahact mech) | P1 |
| Il Na Viroset (Mahact commander) | P1 |
| Stellar Genesis (`muaatbt`) | P1: Avernus placed and moved |
| Absolute Synergy (`naazbt`) | P1 |
| Telepathic (Naalu ability) | P1 |
| Memoria I (Nomad flagship) | P1 |
| Terraform (Titans note) | P1 |
| Blood Ties (Winnu ability) | P1; the Custodians moment already exists, do not duplicate it |
| Lazax Gate Folding (`lgf`) | alpha and beta marks on the system, connections via `WormholeLinkLayer` |
| Devotion (Yin ability) | the ship flies straight into the enemy ship and hits it |
| Yin Ascendant (`yinbt`) | show which alliance ability was received |
| Shard of the Throne | P1: gain, and passing to the new controller |
| The Obsidian | P1 |
| The Silver Flame | P1: the roll is a physical d10 via `dice.record_table_roll`, do not invent dice |

## Context

- The user's "how" per item: `docs/ANIMATIONS_PLAN.md` "Next block - `new`" table and each item's line in the
  faction sections. P1 = the designer proposes the look under the drawing rules at the top of the plan.
- Engine facts: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md` "New" table. Use the
  note fields added by T-0139 and T-0140 (both done).
- Where signature animations live: `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts`
  (`SIGNATURE_FX`) + `SignatureMarks.tsx`, battle variants through `BattleSignatureFx.tsx`; every new entry needs a
  row in `docs/rules/R64.md` 64.5 (guard `tests/test_signature_fx_guard.py`) - put the row text in `## Result`,
  the scribe pastes it. Watch everything at `/dev/fx`.
- Card texts from `assets/`, colours from `assets/factions/<faction>.png`, real unit sprites in the player colour;
  strength follows the card's effect. Dice are physical d10s (`useDiceStage`); never invent dice animations.

## Steps

1. One recipe per item in the existing fx grammar; reuse `PromissoryNote`, unit sprites and map layers.
2. Tests (vitest): each recipe fires on its note/fact and not otherwise; reduced motion handled.
3. Stills into `frontend/test-results/T-0148/`, one or two per item. Work in groups and let the user judge the first group.

## Done when

- Each item plays on the right place on the stills; QA green; `## Result` holds the R64 64.5 /
  `ANIMATIONS_LORE.md` row text per item.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles
npm run build
```

## Out of scope

- `src/` (backend: missing facts go back to the builder ticket named above), sprite sheets, other items.
