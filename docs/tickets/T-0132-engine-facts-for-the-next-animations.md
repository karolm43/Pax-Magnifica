---
id: T-0132
title: Fact sheet - what the engine sends for each planned animation and where its drawing lives
status: done
owner: builder
scope: docs
created: 2026-12-06
---

## Goal

Before any drawing starts, every animation of the paused block has a checked fact line: which engine note
or fact fires it, whether it carries the system (`position`), the units and the victim the drawing needs,
and — for the redraws — the exact `file:line` of today's recipe, glyph, caption and tests. The designer then
starts from facts instead of searching. Read-only: this ticket changes no code.

## Context

- Plan: `docs/ANIMATIONS_PLAN.md` § "Next block — `new` (31)" and every faction line marked
  `🔁 REDRAW (T-0043)` whose `Decision` is not `drop` (15 lines: Argent hero, Bastion hero, Crimson Sever,
  Empyrean Watcher, Empyrean hero, Jol-Nar flagship J.N.S. Hylarim, Jol-Nar hero Rin, Letnev Munitions
  Reserves, Letnev hero Darktalon Treilla, Mentak hero Ipswitch, Ral Nel hero Director Nel, Saar hero Gurno
  Aggero, Xxcha Peace Accords, Xxcha hero Xxekir Grom, Yssaril Mageon Implants).
- Engine notes: `docs/ANIMATIONS.md` §3 step 1 — `ability_notes.note(state, player, key, detail,
  position=...)`; trigger hooks with `covers=` get the position automatically (`triggers._run_visible` →
  `_note_position`). ACTION effects and accepted offers write no note unless they add one (examples
  `titans.awaken`, `muaat.resolve_star_forge`, `sol.orbital_drop`). T-0064 is the model of this audit (six items).
- Frontend side: `frontend/src/domains/game-shell/components/KeyMoments/` (`signatureFx.ts`,
  `heroBoardFx.ts`, `keyMoments.ts`, `KeyMomentStage.tsx`), `shared/ui/SignatureMarks/`,
  `domains/map/components/layers/HeroFxMarks.tsx`, `domains/battle/BattleSignatureFx.tsx`,
  `pages/DevFxPage.catalog.ts`. Unit look: `shared/ui/Unit.tsx`, `shared/ui/Unit/engines.ts`.
- Use `graphify query` / `graphify explain` before grepping; confirm in the files.

## Steps

1. For each of the 31 `new` items write one row in `## Result` → table "New": component key, the engine
   function that resolves it (`file:line`), the note/fact written today (key + fields) or `NONE`, and whether
   `position`, units and victim are present. For U1 units (8 unit upgrades + The Table's Grace) the row says
   instead how the frontend can tell that a unit on the map / in the battle window is the upgraded version
   (owner's researched techs in web-data? a unit field?) with `file:line`.
2. For each of the 15 redraws one row in table "Redraw": key, recipe `file:line`, glyph/drawing `file:line`,
   caption `file:line`, tests `file:line`, and whether it fires in the battle window today.
3. Table "Gaps": every item whose note is missing or lacks a field the drawing needs, with the smallest
   backend change that would add it (function + one line). Do not make the change.

## Done when

- The three tables are in `## Result`, every row with `file:line` evidence; unknowns say `UNKNOWN` and why.
- `status: review`. No file outside this ticket changed.

## QA

```bash
git status --short
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any code change, any change to `docs/ANIMATIONS_PLAN.md` or `docs/rules/`.

## Result

**Corrections (spot-check 2026-12-06, after T-0139/T-0140 landed) - these override the tables below.**
Redraw rows checked (Argent, Letnev, Saar, Ral Nel heroes, Hylarim, header) are reliable. The "Note or fact
today" column and the Gaps table are stale in places; re-grep before relying on a "NONE":
1. Proxima Targeting VI: a note exists, `src/core/hooks/factions/bastion.py:473-476` (`technologies:proxima`,
   "{hits} bombardment hits", position, victim).
2. Gravleash Maneuvers: a note exists, `src/core/hooks/factions/letnev.py:906-909` (`breakthroughs:letnevbt`,
   "bonus on {base_type}", position, units).
3. Terraform: a note exists, `src/core/hooks/factions/titans.py:705-708` (`promissory_notes:terraform`,
   "attached to {planet}", position, planet).
4. Shard of the Throne: `covers="relics:shard"` already at `src/core/relics_passive.py:77`; the gain note has no position.
5. Devotion: the detail is already `"1 hit on {target}"` (`yin.py:458`); drop that gap.
6. Letani Warrior II battle row: the player is read at `BattleFleet.tsx:712-719,832`, not 661/665/778.
7. Feed filter: `keyMoments.ts:477-480`, not 483-486.
Dimensional Tear and Helios space docks have no row in the "New" table.

Read-only audit (2026-12-06). No file outside this ticket was changed.

**How to read the tables.** `note` = an `ability_used` entry in `ability_notes` (the only feed the
signature moments read: `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts:483-486`).
A hook registered with `covers=` gets a generic note with the key of that component and the system
from its context (`src/core/triggers.py:264-292`, position from `src/core/triggers.py:243-261`) - but
only a MANDATORY hook or a `decide` hook with exactly one legal answer runs that path; an accepted
OPTIONAL offer runs `hook.fn` directly and writes no generic note (`src/core/triggers.py:329-358`,
`src/core/triggers.py:760-797`). `✔` = present, `✘` = absent.

**Snapshot caveat.** Several frontend files were being edited by parallel tickets (T-0131 and the
redraw tickets) while this audit ran: `heroBoardFx.ts`, `keyMoments.ts`, `signatureFx.ts`,
`SignatureMarks.tsx`, `HeroFxMarks.tsx` (`git status`). Every `file:line` below was read from the
working tree at audit time; line numbers can drift when those tickets land, so each row also names
the key, mark or function to search for. Engine files (`src/core`, `src/api`) were not being edited.

### New (31 items)

| # | Item (key) | Engine / evidence (file:line) | Note or fact today | position | units | victim |
|---|---|---|---|---|---|---|
| 1 | Letani Warrior II (`lw2`) - U1 | `frontend/src/entities/data/units.ts:781` (upgraded unit, `upgradesFromUnitId: arborec_infantry`, `requiredTechId: lw2`); `src/api/web_player_units.py:64-105` builds `unitsOwned` via `resolve_unit_variant`; sent at `src/api/web_players.py:408,493`; `frontend/src/entities/lookup/units.ts:52-105` prefers the owned upgraded variant | no note - unit look: owner's `unitsOwned` contains `arborec_infantry2` once `lw2` is researched (`frontend/src/entities/data/types.ts:1172`); battle window passes the player: `frontend/src/domains/battle/BattleFleet.tsx:661,665,778`, `frontend/src/domains/battle/BattleOverlay.tsx:743`; map: `frontend/src/entities/game/buildGameContext.ts:122` | n/a | n/a | n/a |
| 2 | Strike Wing Alpha II (`swa2`) - U1 | `frontend/src/entities/data/units.ts:854` (`argent_destroyer2`, `requiredTechId: swa2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 3 | Galvanize (`abilities:galvanize`) | `src/core/hooks/factions/bastion.py:172-181` (MODIFY on `POINT_GALVANIZE_TOKENS`); `src/core/galvanize.py:115-146` (the one place that places tokens) | NONE as an ability note. Activity fact `galvanized` (`src/core/activity.py:1170-1190`, emitted at 1187-1190): `player_id`, `value` = base type, `detail` = zone, `position`, `delta` = count | ✔ (fact) | ✔ (fact: base type + count) | ✘ |
| 4 | Proxima Targeting VI (`proxima`) | `src/core/hooks/factions/bastion.py:446-472` (`on_event` COMBAT_ROUND START, optional) | NONE - optional offer accepted, so no generic note (`src/core/triggers.py:760-797`) | ✘ | ✘ | ✘ |
| 5 | Vortex (`vtx`) | `src/core/hooks/factions/cabal.py:295-310`; note written by `src/core/capture.py:187-199` | `technologies:vtx`, detail "captured N <unit> (<faction>)": position, victim, `lost` | ✔ | ✘ | ✔ |
| 6 | Al'raith Ix Ianovar (`cabalbt`) | `src/core/hooks/factions/cabal.py:519-536` (fracture without roll, ingress window); generic Fracture moment from `fracture_entered` (`src/core/activity.py:1449`) | generic `breakthroughs:cabalbt` (no detail) from `_run_visible` because `_open_ingress_window` has `covers` (`cabal.py:529`, `src/core/triggers.py:290-291`) | ✘ | ✘ | ✘ |
| 7 | Dark Pact (`promissory_notes:dark_pact`) | `src/core/hooks/factions/empyrean.py:529-542` (bonus); return hook `591-599` | `promissory_notes:dark_pact`, detail "you each gain 1 TG"; the return note is generic with position | ✘ | ✘ | ✘ |
| 8 | Blood Pact (`promissory_notes:blood_pact`) | `src/core/hooks/factions/empyrean.py:560-570`; return hook `602-610` | `promissory_notes:blood_pact`, detail "+4 votes"; return note generic with position | ✘ | ✘ | ✘ |
| 9 | I.I.H.Q. Modernization (`keleresbt`) | `src/core/hooks/factions/keleres.py:1231-1241` (`on_event` COMPONENT_GAINED) | `breakthroughs:keleresbt`, detail "gains the Custodia Vigilia planet card" | ✘ | ✘ | ✘ |
| 10 | Super Dreadnought II (`sdn2`) - U1 | `frontend/src/entities/data/units.ts:3795` (`l1z1x_dreadnought2`, `requiredTechId: sdn2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 11 | Gravleash Maneuvers (`letnevbt`) | `src/core/hooks/factions/letnev.py:890-905` (`decide=True`, multi-option) | NONE - the offer is accepted, no note; the chosen ship goes into an effect (`letnev.py:902-905`) | ✘ | ✘ | ✘ |
| 12 | Crimson Legionnaire II (`cl2`) - U1 | `frontend/src/entities/data/units.ts:4207` (`mahact_infantry2`, `requiredTechId: cl2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 13 | Starlancer (`units:mahact_mech`) | `src/core/hooks/factions/mahact.py:1109-1127` (optional `on_event` SYSTEM_ACTIVATED) | own note at `mahact.py:1126-1127`, detail "ends <player>'s turn" | ✘ | ✘ | ✘ |
| 14 | Il Na Viroset (`leaders:mahactcommander`) | `src/core/hooks/factions/mahact.py:803-812` | own note at `mahact.py:810-812`, detail "activates system <pos> again: ..."; the system is only inside the detail string | ✘ | ✘ | ✘ |
| 15 | The Table's Grace (`mentakbt`) - U1 | `frontend/src/entities/data/breakthroughs.ts:334` (card text); breakthrough object with `flipped`: `src/api/web_players.py:188-214`, sent at `573`; `frontend/src/entities/data/types.ts:1078,1106`; Corsair variant `src/core/combat.py:28,118`; `src/core/hooks/factions/mentak.py:1116-1142`; `unitsOwned` gets `mentak_cruiser3` when flipped (`src/api/web_player_units.py:96-99`) and `lookupUnit` prefers it (`frontend/src/entities/lookup/units.ts:102-105`) | no note - unit look and battle effect from `player.breakthrough.flipped` + `unitsOwned` | n/a | n/a | n/a |
| 16 | Prototype War Sun II (`pws2`) - U1 | `frontend/src/entities/data/units.ts:5272` (`muaat_warsun2`, `requiredTechId: pws2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 17 | Stellar Genesis (`muaatbt`) | `src/core/hooks/factions/muaat.py:903-922` (gain: `decide=True` with an `always` choice -> always an offer); move hook `946-972` | gain: NONE. Move: own note `breakthroughs:muaatbt`, detail "Avernus moved to system <pos>" (`muaat.py:971-972`) | ✘ | ✘ | ✘ |
| 18 | Telepathic (`abilities:telepathic`) | `src/core/hooks/factions/naalu.py:140-147` (mandatory `on_event` PHASE END) | generic `abilities:telepathic` (no detail) via `covers`; PHASE context has no system (`src/core/triggers.py:291`) | ✘ | ✘ | ✘ |
| 19 | Absolute Synergy (`naazbt`) | `src/core/hooks/factions/naaz.py:633-656` (ACTION effect) | own note at `naaz.py:655-656`, detail "Eidolon Maximum in system <pos>" | ✘ | ✘ | ✘ |
| 20 | Memoria I (`units:nomad_flagship`) | `src/core/hooks/factions/nomad.py:190-204` (FORBID on a movement point) | NONE - a MODIFY/FORBID point writes no note | ✘ | ✘ | ✘ |
| 21 | Floating Factory II (`ffac2`) - U1 | `frontend/src/entities/data/units.ts:7764` (`saar_spacedock2`, `requiredTechId: ffac2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 22 | Exotrireme II (`exo2`) - U1 | `frontend/src/entities/data/units.ts:7879` (`sardakk_dreadnought2`, `requiredTechId: exo2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 23 | Spec Ops II (`so2`) - U1 | `frontend/src/entities/data/units.ts:9343` (`sol_infantry2`, `requiredTechId: so2`); same `unitsOwned` pipeline | no note - unit look via `unitsOwned` + `lookupUnit` | n/a | n/a | n/a |
| 24 | Terraform (`promissory_notes:terraform`) | `src/core/hooks/factions/titans.py:693-704` (ACTION effect) | NONE - the card is attached, no note (`titans.py:704`) | ✘ | ✘ | ✘ |
| 25 | Blood Ties (`abilities:blood_ties`) | `src/core/hooks/factions/winnu.py:150-157` (PERMIT on `POINT_CUSTODIANS_FREE`) | NONE as a signature note. The custodians removal already feeds the `custodians` moment (`frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts:307-310`) | ✘ | ✘ | ✘ |
| 26 | Lazax Gate Folding (`lgf`) | main game (pok): passive `src/core/hooks/factions/winnu.py:350-380` (MODIFY points) and ACTION `383-399` | NONE - passive points write no note; the ACTION effect writes none | ✘ | ✘ | ✘ |
| 27 | Devotion (`abilities:devotion`) | `src/core/hooks/factions/yin.py:424-461` (optional `on_event` COMBAT_ROUND END) | own note at `yin.py:457-460`, detail "1 hit": position, units (the sacrificed ship), victim; no `lost` (the target may cancel) | ✔ | ✔ | ✔ |
| 28 | Yin Ascendant (`yinbt`) | `src/core/hooks/factions/yin.py:1416-1440` (alliance note), `1447-1455`, `1462-1470` | own note at `yin.py:1435-1439`, detail "alliance: <faction> (<commander>)" | ✘ | ✘ | ✘ |
| 29 | Shard of the Throne (`relics:shard`) | `src/core/hooks/relics_passive.py:71-78` (gain, official: no `covers`), `104-119` (passes to the new controller, has `covers`) | gain: NONE in the main game (the PAX gain note at `relics_passive.py:129-141` is not enabled: `assets/enabled_sources.json` has no PAX). Pass: generic `relics:shard` with position | pass ✔ / gain ✘ | ✘ | ✘ |
| 30 | The Obsidian (`relics:obsidian`) | `src/core/hooks/relics_passive.py:205-219` (`decide=True`) | generic `relics:obsidian` when no choice is needed (single answer path, `src/core/triggers.py:352-357`) | ✘ | ✘ | ✘ |
| 31 | The Silver Flame (`relics:thesilverflame`) | `src/core/hooks/relics_actions.py:528-560` (ACTION effect) | NONE as an ability note; the roll is a table roll (`src/core/dice.py:61-92`) and the relic gain/loss is a `relic` fact (`src/core/activity.py:789-793`) | ✘ | ✘ | ✘ |

### Redraw (15 items)

Hero recipes are `HeroFxRecipe` (`frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts:95-128`),
which has no battle surface. Caption for every hero is the shared `HeroScene`
(`frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx:165-205`: name :189,
title :190, lore :200). Signature moments draw only the board mark - no caption
(`KeyMomentStage.tsx:971-992`). Map signature glyphs are drawn by `SignatureGlyph` through
`HeroFxMarks.tsx:773-779`; battle glyphs by `BattleSignatureFx.tsx:92-97`.

| # | Item (key) | Recipe (file:line) | Glyph / drawing (file:line) | Caption (file:line) | Tests (file:line) | Battle window today |
|---|---|---|---|---|---|---|
| 1 | Argent hero Mirik Aun Sissiri (`argenthero`) | `heroBoardFx.ts:519` | mark "helix": `HeroFxMarks.tsx:303`, DRAW `HeroFxMarks.tsx:704` | HeroScene `KeyMomentStage.tsx:165-205` | `heroBoardFx.test.ts:171` (every hero has a recipe) | no |
| 2 | Bastion hero Lyra Keen (`bastionhero`) | `heroBoardFx.ts:908` | mark "apollo": `BastionFxMarks.tsx:59`, routed `HeroBoardFxLayer.tsx:410,473-474` | HeroScene `KeyMomentStage.tsx:165-205` | `bastionFx.test.ts:47-57`; `heroBoardFx.test.ts:171` | no |
| 3 | Crimson Sever (`sever`) | `heroBoardFx.ts:228` (CRIMSON_BOARD_FX) | `CrimsonFxMarks.tsx:212` (SeverMark), routed `HeroBoardFxLayer.tsx:414-415,470-471` | `KeyMomentStage.tsx:493` (CRIMSON_CAPTION.sever) | `crimsonFx.test.ts:93`; `CrimsonFxMarks.test.tsx:55-56` | no |
| 4 | Empyrean Watcher (`units:empyrean_mech`) | `signatureFx.ts:490`, battle variant `signatureFx.ts:505-506` | `SignatureMarks.tsx:529` (Watcher), GLYPHS `SignatureMarks.tsx:966`; battle through `BattleSignatureFx.tsx:92-97` | none (board-only) | `signatureFx.test.ts:66`; `SignatureMarks.test.tsx:226` | YES - map and battle |
| 5 | Empyrean hero Conservator Procyon (`empyreanhero`) | `heroBoardFx.ts:681` | mark "voideye": `EmpyreanFxMarks.tsx:124`, routed `HeroBoardFxLayer.tsx:396,479-480` | HeroScene `KeyMomentStage.tsx:165-205` | `empyreanFx.test.ts:47,66`; `heroBoardFx.test.ts:171` | no |
| 6 | Jol-Nar flagship J.N.S. Hylarim (`units:jolnar_flagship`) | `signatureFx.ts:231`, battle `signatureFx.ts:234` | `SignatureMarks.tsx:721` (Hylarim), GLYPHS `SignatureMarks.tsx:972` | none (board-only) | `signatureFx.test.ts:14-16`; `BattleSignatureFx.test.tsx:36` | YES - battle-only |
| 7 | Jol-Nar hero Rin, the Master's Legacy (`jolnarhero`) | `heroBoardFx.ts:435` | mark "circuit": `HeroFxMarks.tsx:263`, DRAW `HeroFxMarks.tsx:702` | HeroScene `KeyMomentStage.tsx:165-205` | `heroBoardFx.test.ts:171` | no |
| 8 | Letnev Munitions Reserves (`abilities:munitions`) | `signatureFx.ts:196`, battle `signatureFx.ts:199` | `SignatureMarks.tsx:656` (Munitions), GLYPHS `SignatureMarks.tsx:970` | none (board-only) | `signatureFx.test.ts:14-16`; `BattleSignatureFx.test.tsx:36` | YES - battle-only |
| 9 | Letnev hero Darktalon Treilla (`letnevhero`) | `heroBoardFx.ts:397` | mark "reticle": `HeroFxMarks.tsx:249`, DRAW `HeroFxMarks.tsx:701` | HeroScene `KeyMomentStage.tsx:165-205` | `heroBoardFx.test.ts:53,171` | no |
| 10 | Mentak hero Ipswitch (`mentakhero`) | `heroBoardFx.ts:464` | mark "grapple": `HeroFxMarks.tsx:285`, DRAW `HeroFxMarks.tsx:703` | HeroScene `KeyMomentStage.tsx:165-205` | `heroBoardFx.test.ts:171` | no |
| 11 | Ral Nel hero Director Nel (`ralnelhero`) | `heroBoardFx.ts:938` | mark "signal": `RalNelFxMarks.tsx:72`, routed `HeroBoardFxLayer.tsx:416,454-455` | HeroScene `KeyMomentStage.tsx:165-205` | `ralnelFx.test.ts:57,94`; `heroBoardFx.test.ts:171` | no |
| 12 | Saar hero Gurno Aggero (`saarhero`) | `heroBoardFx.ts:568` | mark "blast": `HeroFxMarks.tsx:474`, DRAW `HeroFxMarks.tsx:707` | HeroScene `KeyMomentStage.tsx:165-205` | `heroBoardFx.test.ts:118-122,189` | no |
| 13 | Xxcha Peace Accords (`abilities:peace_accords`) | `signatureFx.ts:438` | `SignatureMarks.tsx:461` (PeaceSeal), GLYPHS `SignatureMarks.tsx:963` | none (board-only) | `signatureFx.test.ts:14-16`; `SignatureMarks.test.tsx:226` | no |
| 14 | Xxcha hero Xxekir Grom (`xxchahero-te`) | `heroBoardFx.ts:508` | mark "aegis": `HeroFxMarks.tsx:234`, DRAW `HeroFxMarks.tsx:700` | HeroScene `KeyMomentStage.tsx:165-205` | `heroBoardFx.test.ts:63-66,171` | no |
| 15 | Yssaril Mageon Implants (`technologies:mi`) | `signatureFx.ts:537` | `SignatureMarks.tsx:573` (Mageon), GLYPHS `SignatureMarks.tsx:968` | none (board-only) | `signatureFx.test.ts:14-16`; `SignatureMarks.test.tsx:226` | no |

### Gaps

Only items whose note is missing (or lacks a field the planned drawing needs). "One line" means
the smallest change in the function named, not a full implementation.

| Item | Missing | Smallest backend change |
|---|---|---|
| Galvanize | no ability note; only the `galvanized` Activity fact | in `src/core/galvanize.py:145` (after the AFTER event) add `ability_notes.note(state, player_id, "abilities:galvanize", position=position, planet=None if zone == SPACE else zone, units={base_type: placed})` |
| Proxima Targeting VI | no note at all | in `proxima_targeting` (`src/core/hooks/factions/bastion.py:451`) after the rolls add `ability_notes.note(state, player_id, f"technologies:{PROXIMA}", f"{hits} bombardment hits", position=state.active_combat.position, victim=opponent)` |
| Dark Pact | no `victim` (who the other player is) | add `victim=owner` to the note at `src/core/hooks/factions/empyrean.py:542` |
| Blood Pact | no `victim` | add `victim=owner` to the note at `src/core/hooks/factions/empyrean.py:570` |
| I.I.H.Q. Modernization | no `planet` / `position` for Custodia Vigilia | add `planet=CUSTODIAN_FAVOUR_PLANET` (and the Mecatol system as `position`) to the note at `src/core/hooks/factions/keleres.py:1240` |
| Gravleash Maneuvers | no note | in `gravleash` (`src/core/hooks/factions/letnev.py:905`) add `ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}", f"+{len(types)} to {base_type}", position=str(ctx.get("position")), units={base_type: 1})` |
| Starlancer | no `position`, no `victim` | add `position=str(ctx.get("position")), victim=activator` to the note at `src/core/hooks/factions/mahact.py:1126` |
| Il Na Viroset | system only inside `detail` | add `position=str(ctx.get("position") or "")` to the note at `src/core/hooks/factions/mahact.py:810` |
| Stellar Genesis | gain writes no note; the Avernus move note has no `position` | in `stellar_genesis` (`src/core/hooks/factions/muaat.py:922`) add a note with `position=position, planet=AVERNUS`; add `position=dest` to `src/core/hooks/factions/muaat.py:971` |
| Absolute Synergy | no `position` | add `position=position` to the note at `src/core/hooks/factions/naaz.py:655` |
| Terraform | no note | in `terraform` (`src/core/hooks/factions/titans.py:704`) add `ability_notes.note(state, player_id, f"promissory_notes:{TERRAFORM}", f"attached to {planet}", position=<system of planet>, planet=planet)` |
| Lazax Gate Folding | no note (both the passive wormhole points and the ACTION) | add a visible `on_event(SYSTEM_ACTIVATED, AFTER, covers="technologies:lgf")` hook writing `position=<Mecatol position>` (the FORBID points at `src/core/hooks/factions/winnu.py:350-380` cannot write notes) |
| Devotion | the target ship type is not in the note (only the victim) | change the detail at `src/core/hooks/factions/yin.py:458` to `f"1 hit on {target}"` (`lost` would be false - SUSTAIN DAMAGE may cancel) |
| Yin Ascendant | the received faction is only inside `detail` | write the faction id instead of the display name at `src/core/hooks/factions/yin.py:1437` so the frontend can resolve the emblem |
| Shard of the Throne | the official gain writes no note | add `covers="relics:shard"` to `shard_gained` (`src/core/hooks/relics_passive.py:71-78`) |
| The Silver Flame | no note | after `record_table_roll` (`src/core/hooks/relics_actions.py:551`) add `ability_notes.note(state, player_id, "relics:thesilverflame", f"rolled {result}", position=player.home_position)` |

No gap (the drawing can be driven by what exists): Vortex (position + victim + `lost`),
Memoria I and Blood Ties (no backend change needed - Memoria's link is computable from the public
board, `src/core/hooks/factions/nomad.py:180-195`; Blood Ties can ride the existing `custodians`
moment, `keyMoments.ts:307-310`), Telepathic and The Obsidian (their drawings live on the strategy
card / a secret objective in hand, not on the board), and Al'raith Ix Ianovar (The Fracture sits at
fixed positions, `src/core/fracture.py:101-103`).
