---
id: T-0064
title: Every animation that will be redrawn is seen in a real game and knows its real pieces
status: done
owner: builder
scope: mixed
created: 2026-12-04
---

## Goal

Before a designer draws the next 22 redraws and 6 new animations, each of them is known to play at a moment when the player can see it, at the right place, with the units, planets and players
of the real event. The designer then only draws.

## Context

- List and verdicts: `docs/tickets/T-0043-faction-animation-review.md` (accepted). Yin hero and Indoctrination are finished (T-0063).
- Redraws: heroes Argent, Bastion, Empyrean, Jol-Nar, Letnev, Mentak, Saar, Xxcha, Ral Nel; signatures `empyrean_mech`, `parasite-obs`, `mi`, `peace_accords`, `munitions`,
  `jolnar_flagship`; moments `sundered`, `sever`, `mirrorswap`, `seethe`, `galvanize`, `icon`, `miniaturize`.
- New: Devotion and Van Hauge (Yin), Vortex (Cabal), Pillage (Mentak), Harrow (L1Z1X), Quash (Xxcha).
- What went wrong before: Indoctrination and Edict were hidden under the battle window (T-0060), Star Forge guessed the unit (T-0058), Ambush showed ships that were not there (T-0062).
  The fields `position`, `planet`, `units`, `victim`, `lost` of a note and `hero_units` / `hero_ships` of a hero entry exist and are public.
- The agenda window hides the map as well (Quash, perhaps others).

## Steps

1. For each of the 28, from the code and the timing windows of the engine: when it fires, which window is open then (map, battle, agenda, invasion), where it draws today, which public facts the
   entry has and which are missing for "never more pieces than the card moves". A table in the `## Result`, one row each, with `file:line`.
2. Add the missing public facts with the existing fields (a new field only if none fits), with a test per hook.
3. Route what is hidden: in a combat to the battle window (`battle` recipe, same glyph) as in T-0060. For the six new ones no recipe yet: only the facts and the place are prepared. For the agenda
   window only write down what would be needed.
4. `/dev/fx`: entries of the redraws use realistic facts (units, planets, victim), so that the designer sees the real case.

## Done when

- The table covers all 28; the tests of step 2 are green; nothing that fires in a combat is drawn under the battle window.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check <changed python files>
uv run mypy <changed python files>
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle
```

## Out of scope

- Any new or changed drawing, size, colour or timing; `domains/tutorial`, `domains/agenda`, `domains/setup`.

## Answer of the orchestrator (2026-12-04, 23:40)

1. The four hidden drawings (`mentakhero`, `bastionhero`, `sundered`, `galvanize`): route (a), but **not here**. The designer makes battle versions when they are redrawn. In this ticket only their public facts
   are completed, and the table says "needs a battle drawing". `galvanize` and `miniaturize` are removed in T-0065: no work on these two.
2. `units:empyrean_mech`: yes, conditional routing (battle window open -> battle, else map); its glyph exists.
3. Step 2 (missing public facts with existing fields, a test per hook) and step 4 go ahead for all others, the six new candidates included: facts only, no recipe.

## Result

Status: `review`. Step 1 table is below; step 2, the conditional Watcher routing and step 4 are in. The four
map-only drawings that fire in a combat are marked **needs a battle drawing** (the designer supplies them in the
redraw); `galvanize` and `miniaturize` are left for T-0065.

### Step 1 — the 28, where they fire and what the entry knows

Legend: *window* = what covers the map at that moment; *entry* = the public fact the animation receives.

| # | Item | Hook / effect (`file:line`) | Fires / window | Draws today (`file:line`) | Facts in the entry | Missing before step 2 / hidden |
|---|---|---|---|---|---|---|
| 1 | hero `argenthero` | `argent.py:553` (effect; no note — generic hero note) | ACTION / map | `heroBoardFx.ts:631`, target `ships` | `area` gain/loss from unit diff (`activity.py:705-718`) | `hero_ships` (real moved types/counts); fixed shadows `dd,dd,fs,dd` |
| 2 | hero `bastionhero` | `bastion.py:716`, note `bastion.py:751` | UNIT_DESTROYED / **battle** (map only if destroyed outside combat) | `heroBoardFx.ts:1020`, target `active` | note detail only | `position`, `victim`, `lost` added; **needs a battle drawing** (`ApolloMark`, `BastionFxMarks.tsx:77`) |
| 3 | hero `empyreanhero` | `empyrean.py:465`, note `:486` | ACTION / map | `heroBoardFx.ts:793` | `frontier`/`explore` areas (`activity.py:695-704`) | none (places tokens, not units) |
| 4 | hero `jolnarhero` | `jolnar.py:701` (no note) | ACTION / map | `heroBoardFx.ts:547`, target `units` | tech facts only | no pieces/places (target is a board guess, allowed: the card moves none) |
| 5 | hero `letnevhero` | `letnev.py:494`, silent effect `:500` | ACTION / map | `heroBoardFx.ts:509`, target `ships` + fixed shadows | effect fact only | none (moves no pieces); shadows are a fixed list |
| 6 | hero `mentakhero` | `mentak.py:571`, silent effect `:580` | COMBAT START / **battle** | `heroBoardFx.ts:576`, target `active` | silent effect only | `position`, `victim` added; **needs a battle drawing** (`Grapple`, `HeroFxMarks.tsx:285`) |
| 7 | hero `saarhero` | `saar.py:622`, note `:648` | ACTION / map | `heroBoardFx.ts:680` | note text only | `position`, `lost` (destroyed infantry/fighters), `victim` when one owner |
| 8 | hero `xxchahero-te` | `xxcha.py:584` (no note) | ACTION / map | `heroBoardFx.ts:620`, target `defense` | `area` gains from unit diff | planets + placed PDS/mech counts (`hero_units`); target shows every PDS/mech, not just the placed |
| 9 | hero `ralnelhero` | `ralnel.py:915`, effect `:932`, note `:934` | LAST_PLAYER_PASSED / map | `heroBoardFx.ts:1050` | `ralnel_signal` areas (`keyMoments.ts:202`) | none (no pieces) |
| 10 | sig `units:empyrean_mech` | `empyrean.py:832`, note `:852` | card played / map **or battle** | `signatureFx.ts:488` | `position`, `planet` | `victim` added; **conditional battle** — `battle` while one is open, map otherwise (`watcher`, `SignatureMarks.tsx:983`) |
| 11 | sig `technologies:parasite-obs` | `firmament.py:805`, note `:813` | TURN START / map | `signatureFx.ts:472` | `position`, `planet` | `victim`, `lost: {infantry: 1}` |
| 12 | sig `technologies:mi` | `yssaril.py:368`, note `:382` | ACTION / map | `signatureFx.ts:523` | `position` | `victim` (whose home is shown) |
| 13 | sig `abilities:peace_accords` | `xxcha.py:209`, note `:223` | STRATEGIC_ACTION (Diplomacy) / map | `signatureFx.ts:420` | `position`, `planet` | none |
| 14 | sig `abilities:munitions` | `letnev.py:196`, note `:207` | COMBAT ROUND START / battle | `signatureFx.ts:178` (battle) | `position` | none (dice, not pieces) |
| 15 | sig `units:jolnar_flagship` | `jolnar.py:138`, note `battle.py:550` | combat roll / battle | `signatureFx.ts:213` (battle) | `position` | none |
| 16 | moment `sundered` | `unit_ops.py:104`, effect `:122` | unit moved/placed into Ahk Creuxx / map **or battle/invasion** | `heroBoardFx.ts:290` | `position`, `victim`, `count` (`activity.py:1063`) | `units` added; **needs a battle drawing** (`SunderedMark`, `CrimsonFxMarks.tsx:269`) |
| 17 | moment `sever` | `crimson.py:1070` | ACTION / map | `heroBoardFx.ts:306` | token fact (`keyMoments.ts:567`) | none (public token, no pieces) |
| 18 | moment `mirrorswap` | `crimson.py:631`, `:820`, effect `:872` | ACTION / map | `heroBoardFx.ts:275` | two systems (`activity.py:1068`) | the two ship types (and owner) to draw real sprites |
| 19 | moment `seethe` | `firmament.py:474`, effect `:488` | plot reveal / map | `heroBoardFx.ts:413` | `position` (`activity.py:1154`) | `planet` + destroyed units |
| 20 | moment `galvanize` | `galvanize.py:115`; `bastion.py:344/378/573/624` | COMBAT END or UNIT_DESTROYED / **battle** (map outside combat) | `heroBoardFx.ts:175` | type/zone/position/count (`activity.py:1014`) | no work here — T-0065 removes it |
| 21 | moment `icon` | `bastion.py:815`, effect `:835` | UNITS_PRODUCED / map | `heroBoardFx.ts:194` | from/to (`activity.py:1023`) | produced ship types/counts |
| 22 | moment `miniaturize` | `ralnel.py:385`, effect `:350` | TACTICAL END / map | `heroBoardFx.ts:348` | planet/position/count (`activity.py:1099`) | no work here — T-0065 removes it |
| 23 | new Devotion | `yin.py:343`, note `:368` | COMBAT_ROUND END (space) / battle | no recipe | note detail only | `position`, `victim`, `lost` (the sacrificed own ship); place = battle |
| 24 | new Van Hauge | `yin.py:809` (no note) | UNIT_DESTROYED / battle | no recipe | nothing | a note with `position` + the ships destroyed; place = battle |
| 25 | new Vortex | `cabal.py:278` → `capture.py:161` | ACTION / map | no recipe | `position`, `lost`, `victim` (`capture.py:171`) | none (captured from reinforcements, so no planet) |
| 26 | new Pillage | `mentak.py:284`, note `:264` | TG gain / transaction / map | no recipe | `position` | `victim` |
| 27 | new Harrow | `l1z1x.py:256`, note `:282` | COMBAT_ROUND END (ground) / battle | no recipe | `position`, `planet` | `victim` (the defender); kills are not known here, so no `lost` |
| 28 | new Quash | `xxcha.py:253`, note `:266` | AGENDA_REVEALED / **agenda** | no recipe | note text only | not a board mark: an agenda-window caption needs the note plus an agenda surface (like `boardCaption`), no `position`/pieces |

All facts above are public board facts; no hand, secret objective or face-down plot is read.

### Step 2 — what was added (existing fields only)

| Item | Fact added | Where |
|---|---|---|
| Argent hero | `hero_ships` = the ships that really arrived (rift losses excluded) | `argent.py` silent effect `leaders:argenthero:helix` |
| Bastion hero | note `position`, `victim` (one owner only), `lost` (destroyed types) | `bastion.entity_apollo` |
| Mentak hero | note `position` (combat system), `victim` (opponent) | `mentak.sleeper_cell` |
| Saar hero | note `position`, `lost` (destroyed infantry/fighters), `victim` when one owner | `saar.armageddon_relay` |
| Xxcha hero | `hero_units` = units really placed per planet | `xxcha.planetary_defense_nexus` silent effect `leaders:xxchahero-te:units` |
| Watcher | note `victim` (the card's player) | `empyrean.watcher` |
| Neural Parasite (Obsidian) | note `victim`, `lost: {infantry: 1}` | `firmament.neural_parasite_obsidian` |
| Mageon Implants | note `victim` | `yssaril.mageon_implants` |
| Sundered | effect `units` (destroyed intruders) → fact `sundered.units` | `unit_ops.destroy_intruders`, `activity._breach_facts` |
| Ahk Ravin's swap | effect/fact `units` = the two ship types | `crimson.resolve_swap`, `activity._breach_facts` |
| Seethe | effect/fact `planet` + `units` (destroyed) | `firmament.seethe_reveal`, `activity._plot_facts` |
| The Icon | effect/fact `units` = the ships really moved | `bastion.the_icon`, `activity._galvanize_facts` |
| Devotion | note `position`, `units` (the sacrificed own ship), `victim` | `yin.devotion` |
| Van Hauge | new note `position`, `lost` (every ship destroyed), `victim` when one owner | `yin.van_hauge` |
| Pillage | note `victim` | `mentak._pillage` |
| Harrow | note `victim` (the defender) | `l1z1x.harrow` |
| Vortex | already complete (`position`/`lost`/`victim`); test now asserts it | `capture.note_capture` |

Frontend data path: `keyMoments.ts` carries `crimson.units/lost`, `obsidian.planet/units`, `icon.units`;
`KeyMomentStage` passes them to the run (the current drawings ignore them, like `units`/`lost` before a redraw).
`HeroFxRun.lost` is the new carrier for a map moment's destroyed units. `R64.md` 64.4/64.5 documents the contract.

### Step 3 — hidden in a combat

- `units:empyrean_mech` (Watcher): conditional routing. `SIGNATURE_FX[...].battle` is used when
  `gameState.activeCombat` or `activeInvasion` is set, the map recipe otherwise (`surfaceRecipe`,
  `KeyMomentStage`). The `watcher` glyph is in `BATTLE_MARKS`.
- `leaders:mentakhero`, `leaders:bastionhero`, `moment:sundered`: their facts are complete, but the drawings
  (`Grapple`, `ApolloMark`, `SunderedMark`) exist only in map layers; **needs a battle drawing** — the designer
  supplies it in the redraw (orchestrator answer 1). No battle version was invented here.
- `moment:galvanize` and `moment:miniaturize`: no work, T-0065 removes them.
- Quash: the agenda window needs an agenda-surface caption (the note is public and names no board place); no
  board fact is missing, so nothing was added.

### Step 4 — `/dev/fx`

The redraw entries now show realistic facts: Argent `heroShips`, Xxcha `heroUnits`, Saar `lost`/`victim`,
Bastion `lost`/`victim`, Mentak `victim`; Watcher and Mageon `victim`, Neural Parasite `lost`/`victim`;
Sundered `lost`, Mirrorswap `units`, Seethe `planet`/`units`, The Icon `units`.

### Tests

One per hook/effect: `test_argent` (hero ships), `test_bastion` (Apollo note), `test_mentak` (Sleeper Cell and
Pillage notes), `test_saar` (Armageddon note), `test_xxcha` (hero units), `test_empyrean` (Watcher victim),
`test_firmament` (Parasite note, Seethe effect), `test_yssaril` (Mageon victim), `test_yin` (Devotion and Van
Hauge notes), `test_l1z1x` (Harrow victim), `test_cabal` (Vortex note), `test_activity` (Sundered/Swap/Icon
units). Frontend: `signatureFx.test.ts` (Watcher conditional surface), `crimsonFx`/`firmamentFx`/`bastionFx`
unit tests, `heroBoardFx` types.

### QA (this session, real output)

- `uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py` — 70 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions` — 1756 passed.
- `uv run pytest -q` on the thirteen changed faction/activity test files — 516 passed.
- `uv run ruff check <13 src files + 13 test files>` — No issues found.
- `uv run mypy <the same files>` — No issues found.
- `npx tsc --noEmit -p tsconfig.app.json` — No errors found.
- `npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks src/domains/battle/BattleSignatureFx.tsx src/domains/battle/battleSignatureStore.ts src/domains/battle/BattleSignatureFx.test.tsx` — No issues found.
- `npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle` — 621 passed.

### Skipped

- `npm run e2e` (forbidden in this ticket).
- `npm run build`: no asset, asset import or Vite config changed.
- A live game with a backend state: the data path is covered by engine/activity/moment tests; `/dev/fx` is the
  still surface for the designer (T-0043/T-0054 already validated it in a browser).
- Sounds by ear: no recipe sound changed.
- `domains/tutorial`, `domains/agenda`, `domains/setup`: other builders own them; no file there changed.

### Open questions

- `leaders:mentakhero`, `leaders:bastionhero`, `moment:sundered`: the battle drawing is still missing (answer 1
  defers it to the designer). Their data is ready; the map mark remains hidden while the battle window is open.
- Several owners on one note (Apollo, Armageddon Relay, Van Hauge): `victim` is one player, so it is omitted when the
  destroyed pieces belong to more than one player; the types are still in `lost`.
