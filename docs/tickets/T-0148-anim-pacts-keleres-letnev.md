---
id: T-0148
title: Animations - review of the old ones and the frozen faction and relic signatures (trial of GPT-6.3 Astra)
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

The user knows which old animations are worth keeping, and the frozen ones start to exist. The ticket is also a trial: it runs on
`openai/gpt-6.3-astra#high`, so that the user can compare its work and pace with the Opus designer. Unfrozen by the user on 2026-12-25.

**You have full artistic freedom** (user, 2026-12-25). Look, motif, style, pace, length, strength, technique: all yours. Surprise the user.

Two parts, and the user watches in between:

- **Part 1**: your verdict on all old animations, at least five frozen ones drawn, and as many old ones redrawn as you want to show. Then stop.
- **Part 2** (after the user has watched): the rest, in the direction the user liked.

## Context

The user's words (2026-12-25): "dajmy też 1 ticket astrze 6.3 do animacji może zobaczymy jak działa te zamrożone i przejrzeć starych".
And the same day: "a co do astry niech ma pełnie władzy arystycznej niech jej nic nie ogranicza".

**Where it runs.** In its own worktree `..\pax-anim-lane` (branch `anim-lane`, made from `main`), beside the Opus designer. It is the one exception to "one designer at a time".
Never touch `:8000`, `:5173`, `saves/` or the other worktrees.

**What the freedom covers.** For this ticket the art rules of the repository are background, not orders: the tone, motif and scope rules of `docs/ANIMATIONS.md`, the tiers of `docs/rules/R64.md`
64.4 and 64.5, the drawing rules of `docs/ANIMATIONS_PLAN.md`, `frontend/src/ds/STYLE.md` and the design rules in `designer.md`. You may break any of them, build a new animation system, use another
technique (canvas, WebGL, shaders, video), add your own images and sounds, animate mechs and flagships, and redraw what was accepted before, the battle flight included.
`docs/ANIMATIONS_LORE.md`, the card texts and pictures in `assets/`, and `docs/ANIMATIONS_FEEDBACK.md` (what the user disliked before) are there for inspiration.

**What stays, because it is not about art:**

- The animation shows what really happened in the game: who, where, which card. It changes no rule, no result and no request; the result of a die comes from the engine.
- The game never gets stuck: an animation ends or can be skipped, and with reduced motion the player still sees what happened.
- The repository is public: no artwork, video or sound taken from somebody else's game or film.

**Where things live.** `KM/` = `frontend/src/domains/game-shell/components/KeyMoments/`.

- Recipes: `KM/signatureFx.ts` (`SIGNATURE_FX`, 28 entries), `KM/heroBoardFx.ts` (heroes and board moments, about 50), `KM/heroBattleFx.ts`.
- Drawings: `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx`, `frontend/src/domains/map/components/layers/*FxMarks.tsx`, battle through `frontend/src/domains/battle/BattleSignatureFx.tsx`.
- Watch everything at `/dev/fx` (catalogue: `frontend/src/pages/DevFxPage.catalog.ts`) and `/dev/scene-fx`.
- Guard `tests/test_signature_fx_guard.py`: every new entry needs a row in `docs/rules/R64.md` 64.5. Put the row text in `## Result`, the orchestrator pastes it.

**Frozen animations.** An animation starts from an `ability_used` note of the engine. All notes below exist, except Memoria's (T-0917) (checked 2026-12-25; line numbers move).
The right column is what the user once said; since 2026-12-25 it is a hint, the look is yours. The part column is a proposal too: draw them in the order you like.

| Part | Component | Note key, where it is written | What the user said |
|---|---|---|---|
| 1 | Gravleash Maneuvers (Letnev) | `breakthroughs:letnevbt`, `src/core/hooks/factions/letnev.py:920` | free |
| 1 | Stellar Genesis (Muaat) | `breakthroughs:muaatbt`, `muaat.py:991` and `:1042` | free: Avernus placed and moved |
| 1 | Absolute Synergy (Naaz-Rokha) | `breakthroughs:naazbt`, `naaz.py:649` and `:718` | free |
| 1 | Terraform (Titans note) | `promissory_notes:terraform`, `titans.py:710` | free |
| 1 | Devotion (Yin) | `abilities:devotion`, `yin.py:476`, detail `1 hit on <ship>` | the ship flies straight into the enemy ship and hits it |
| 1 | Starlancer (Mahact mech) | `units:mahact_mech`, `mahact.py:1127`, names the system and the player whose turn ends | free |
| 1 | Eidolon and Z-Grav Eidolon (Naaz-Rokha mech) | `units:naaz_mech` and `units:naaz_mech_space`, `naaz.py:427` and `:436` | free. An animation exists in the battle window (`eidolon` in `signatureFx.ts`): make it worth a place on this list, or a new one |
| 2 | Memoria I and Memoria II, the jump (Nomad flagship) | `units:nomad_flagship` and `units:nomad_flagship2`, from T-0917: `source_position` and `position` are the two ends of the jump | free. The ship jumps between its system and one with a Nomad mech; II is the upgrade of I |
| 2 | Dark Pact, Blood Pact (Empyrean notes) | `empyrean.py:537`, `:566` | a simple animation on the note in hand, reuse `PromissoryNote` |
| 2 | I.I.H.Q. Modernization (Keleres) | `breakthroughs:keleresbt`, `keleres.py:1284` | free |
| 2 | Il Na Viroset (Mahact commander) | `leaders:mahactcommander`, `mahact.py:810` | free |
| 2 | Telepathic (Naalu) | `abilities:telepathic`, `naalu.py:144`, no place on the map: it belongs on the strategy card | free |
| 2 | Blood Ties (Winnu) | `winnu.py:155` only permits, it may write no note | free; the Custodians moment exists, do not duplicate it. "Nothing to add" is a valid answer |
| 2 | Lazax Gate Folding (Winnu) | `technologies:lgf`, `winnu.py:417` | alpha and beta marks on the system, connections through `WormholeLinkLayer` |
| 2 | Yin Ascendant | `breakthroughs:yinbt`, `yin.py:1615`, detail `alliance: <faction name> (<commander>)` | show which alliance ability was received |
| 2 | Shard of the Throne | `relics:shard`, `src/core/hooks/relics_passive.py:78`, `:111` | free: the gain, and passing to the new controller |
| 2 | The Obsidian | `relics:obsidian`, `relics_passive.py:301` | free; it belongs on a secret objective in hand |
| 2 | The Silver Flame | `relics:thesilverflame`, `src/core/hooks/relics_actions.py:571` | free; the roll is a physical d10 (`dice.record_table_roll`), never invent dice |

**Special effects in battle, part 1** (user, 2026-12-25: "chcę żeby mechy naaz i memoria miały też specjalne efekty w walce"). In the battle window these units are recognised at a glance by how they fight:

- the Naaz-Rokha mechs: Eidolon in ground combat, Z-Grav Eidolon in space combat, Eidolon Maximum (`naaz_voltron`, both; it repairs itself at the start of every round, note from T-0917);
- Memoria I and Memoria II (`nomad_flagship`, `nomad_flagship2`), and II looks stronger than I. The real unit has several dice, ANTI-FIGHTER BARRAGE and SUSTAIN DAMAGE.

What the effects are (entrance, shots, hits, barrage, sustain, repair, death) is up to you. They follow the real rolls and hits of the battle and never hide the dice or the result. Show each one on a `/dev` page, so that the user can start it with a click.

Starlancer, both Memorias and the Eidolon were put on the list by the user on 2026-12-25; the old rule "mechs and flagships get no animations" does not count for them. Memoria can be drawn on `/dev/fx` before T-0917 is merged.

**Neighbours.** T-0908 changes `KM/PhaseSweep.module.css` at the same time. If you change it too, say so in `## Result`; the orchestrator merges the two.

## Steps

Part 1:

1. Write the start time into `## Progress` (and the end time of each part later): the user compares the pace.
2. Review: watch every entry of `/dev/fx` and `/dev/scene-fx` in motion, not from the code alone. One table in `## Result`: name, verdict (`keep`, `fix`, `redraw`, `drop`), one sentence why. Your eye is the measure.
3. Draw the battle effects of the Naaz-Rokha mechs and of both Memorias, at least five frozen animations, and redraw the old ones you want to show. Each is on `/dev/fx`, so that the user can start it with a click.
4. Tests (vitest): each animation starts from its own note and from no other one, and ends. Old tests that pin the look you replaced may be changed.
5. One still of each new or redrawn animation in `frontend/test-results/T-0148/` with one `index.html`; no stills of the old ones. Then `status: review` and stop.

Part 2, after the user has watched: steps 3 to 5 for the rest of the table and for the redraws the user picked.

## Done when

- The review names every entry of `/dev/fx` and `/dev/scene-fx`; none is missing.
- Each animation plays when and where its effect happens, once per effect, ends by itself or can be skipped, and has a version for reduced motion.
- `## Result` says in a sentence or two what the idea of each one is, and holds the row texts for `docs/rules/R64.md` 64.5 and `docs/ANIMATIONS_LORE.md`.
- The Naaz-Rokha mechs and both Memorias have their own effects in the battle window; I and II can be told apart, and so can Eidolon and Eidolon Maximum.
- The user has watched Part 1 at `/dev/fx` in the running worktree before reviews, QA and Part 2 (in the morning of 2026-12-26).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments src/domains/battle src/pages
npx vitest --run src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments src/domains/battle src/pages
npm run build
cd ..
uv run pytest -q tests/test_signature_fx_guard.py
```

## Out of scope

- `src/`: a missing note goes into `## Result`, the director makes a ticket of it.
- The rules and results of the game, requests, phone layouts.
- Windows and panels of other tickets: their look belongs to T-0882, T-0909 and T-0866.
