---
id: T-0947
title: Faction ships keep their own shots, redone in the style of the new battle
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

The ten faction ships with a shot of their own fit into the battle of T-0946. Each one is still recognised at once and keeps its idea from the lore, but it looks like a modern
weapon of the same world and no longer like the old neon.

## Context

- Spec, binding: `docs/plans/battle-weapons-and-scale.md`, decisions 1, 5, 6, 8 and 11. **Starts only when the user has accepted the look of T-0946**: that look is the measure.
- The user asked on 2026-12-25 what happens to the special faction units; this ticket is the answer.
- Lore of every ship: `frontend/src/entities/lore/cardLore.ts`, read only (it belongs to the user). Which unit is which: `frontend/src/shared/ui/Unit/factionUnit.ts`.
- Looks in `frontend/src/domains/battle/BattleOverlay.module.css` (line numbers of 2026-12-25, T-0946 moves them); origins of the shots in `BattleVolley.tsx` (`relayOrigin`,
  `destroyerOrigin`, `cruiserOrigin`, `exoOrigin`, `protoOrigin`, `carrierOrigin`, `fighterOrigin`):

| Ship | Faction | Relative of | Idea that stays |
|---|---|---|---|
| Strike Wing Alpha I / II | Argent | point defence | twin guns; II: a wingman dives in and fires |
| Exile I / II | Crimson | point defence | a crimson slash; II: out of a breach close to the target |
| Linkship I / II | Ral Nel | point defence | shared targeting data; II: the batteries behind the line fire |
| Saturn Engine I / II | Titans | torpedo or lance | an old fusion lance; II: keeps closing in |
| Corsair | Mentak | torpedo | a dark dart out of the blind spot, the prize flies back |
| Super Dreadnought I / II | L1Z1X | railgun | plasma batteries; II: red optical arrays fire too |
| Exotrireme I / II | Sardakk | railgun | a carapace slug; II: the hull rams forward |
| Prototype War Sun I / II | Muaat | sun lance | a prominence out of the sun; II: slag falls on the target |
| Advanced Carrier I / II | Sol | torpedo | assault boats; II: drop pods |
| Hybrid Crystal Fighter I / II | Naalu | tracers | crystal slivers; II: a second crystal beside it |

- Attributes `data-sdn`, `data-dd`, `data-ca`, `data-exo`, `data-proto`, `data-cv`, `data-hcf` on the ship and the shot choose the look. Nekro can own such units too.
- Drives, auras and entrances of these ships belong to the ticket as far as they clash with the new style; the entrance of the Prototype War Sun stays.

## Steps

1. The shots of the ten ships, with hits and misses, built from the weapons of T-0946.
2. Drives and auras that clash with the new style.
3. **Stop: the user judges them in the running preview**, one battle or `/dev` page where all ten can be seen after each other. Address and command in `## Result`.
4. After the yes: adapt the tests in `frontend/src/domains/battle/` and the lines on these ships in `docs/ANIMATIONS.md`.

## Done when

- The user accepts the ten ships.
- Beside an ordinary ship of its class each one looks like the same world, and can still be told from it and from the others.
- Version II is visibly stronger than version I.
- Shots start on the ship, or on the point the lore gives them (wingman, breach, batteries, blind spot), and hits land at the planned time.
- Nothing is drawn over the centre column, the dice, the HP bars or the unit tables; no text in an animation.
- Looks that nothing uses any more are gone from the CSS.
- Reduced motion works as before.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/shared/ui/Unit
npx vitest --run src/domains/battle src/shared/ui
```

## Out of scope

- Ground units (Letani, Crimson Legionnaire, Spec Ops, Hel-Titan, mechs), the Tyrant's Lament, the signature shots of T-0148.
- Own weapons for the other flagships (backlog), unit sprites, the map, sounds from new files.
