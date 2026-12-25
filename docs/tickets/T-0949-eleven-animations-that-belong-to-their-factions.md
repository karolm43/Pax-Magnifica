---
id: T-0949
title: Eleven animations that could belong to anybody get a picture of their own faction (GPT-6.3 Astra)
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

The last animations that `docs/ANIMATIONS_LORE.md` calls weak or wrong are drawn anew, so that the player recognises at once whose card it is and what it did.

**Runs on `openai/gpt-6.3-astra#high` with full artistic freedom** (user, 2026-12-25), as T-0148. Look, motif, style, pace, length, technique: all yours. Reviews say nothing about taste.

## Context

- User, 2026-12-25: asked whether there is something for Astra; "tak na wszystko" to this list of eleven.
- What the user said about your earlier work: animations must have **weight**; **no text in an animation** (no words, numbers, captions); they did not understand Terraform and Stellar Genesis at first: what happened
  must be clear without an explanation.
- Rows with card text, today's drawing, why it does not fit and an idea: `docs/ANIMATIONS_LORE.md`. The ideas are hints, not orders.

| Animation | Id | What it does | Why it is weak today | Idea |
|---|---|---|---|---|
| Rin (Jol-Nar hero) | `hero:jolnarhero` | every technology that is not a unit upgrade becomes another one of its colour | a printed circuit, any computer | aquatic Hylar: a tank, the cards change in the water |
| Conservator Procyon (Empyrean hero) | `hero:empyreanhero` | a frontier token in every system without planets, then explores | an eye; the Empyrean are faceless and the eye is the Obsidian's | a leathery wing folds over the token and reads it |
| Xxekir Grom (Xxcha hero, Thunder's Edge) | `hero:xxchahero-te` | up to 4 PDS or mechs on own planets | a plain force dome | the dome is a Xxcha shell with growth rings |
| Neural Parasite (Obsidian) | `signature:technologies:parasite-obs` | destroys 1 enemy infantry beside own infantry | a syringe | cosmic horror: a filament out of the shadow of the own infantry |
| Subatomic Splicer (Crimson) | `signature:technologies:subatomic` | a destroyed ship is produced again at the home dock | shards join, a stock picture | the ship steps out of the light of a breach over the dock |
| Nanomachines (Ral Nel) | `signature:technologies:nanomachines` | place a PDS, repair units or swap action cards | a nano grid | a PDS out of a lattice of contract tiles |
| Visionaria Select (Deepwrought) | `signature:breakthroughs:deepwroughtbt` | others pay to research, the owner gains it too | a laboratory beam | a dome comes up from the ocean with the technology |
| The Icon (Last Bastion) | `moment:icon` | produced ships appear in a system with own token and ground force | a gold banner with an Earth phoenix | the white iron standard on the spire |
| Sundered (Crimson) | `moment:sundered` | enemy units that enter the home system are destroyed | claws, which the Crimson do not have (the only `no` of the list) | hulls shred into red static as they cross the border |
| Ahk Ravin (Crimson commander) | `moment:mirrorswap` | two ships change places | a glass mirror | two echoes swap in a red shimmer |
| Seethe (Firmament plot) | `moment:seethe` | destroys all units on a planet of the puppeted player | a boiling planet, the victims cannot be seen | the infantry dissolves in the blisters |

- Where things live (`KM/` = `frontend/src/domains/game-shell/components/KeyMoments/`): recipes `KM/signatureFx.ts`, `KM/heroBoardFx.ts`; drawings `frontend/src/shared/ui/SignatureMarks/**`,
  `frontend/src/domains/map/components/layers/*FxMarks.tsx`. Everything can be watched at `/dev/fx`.
- What stays, because it is not about art: the animation shows what really happened (who, where, which card, which units); it changes no rule, result or request; it ends or can be skipped; with reduced motion the player
  still sees what happened; the repository is public, so nothing taken from somebody else's work.
- Others work beside you: `ActivityPanel`, `Notifications`, `offers` (T-0909), `StatusPhasePanel` (T-0944), tokens on the map (T-0948). None of these files is yours.

## Steps

1. Draw the eleven. A real one in the game is worth more than a pretty one in the gallery: check each at least once on a real map with real positions, also at the edge of the map and with several targets.
2. **Stop: the user watches them** at `/dev/fx` in a preview. Address, order and what to look at in `## Result`.
3. After the yes: tests, and the new texts for `docs/rules/R64.md` 64.4 and 64.5 and the rows and counts of `docs/ANIMATIONS_LORE.md`.

## Done when

- The user accepts each of the eleven, or says which one stays as it was.
- No words, numbers or captions; the guards of T-0931 are green.
- Two animations at the same time, a skipped one and a reloaded page leave nothing on the map; the frame rate at 2560x1440 is no worse than with the old one.
- `docs/ANIMATIONS_LORE.md` has no `no` and no `weak` left among these eleven.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_tickets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments src/pages
npx vitest --run src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments src/pages/DevFxPage src/styles
npm run build
```

## Out of scope

- When an animation starts, notes of the engine, sounds of other scenes; the battle window (T-0946, T-0947); Galvanize and Miniaturization, which were removed in T-0065.
