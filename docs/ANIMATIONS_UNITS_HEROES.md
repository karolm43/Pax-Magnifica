# Unit and hero animations - status (2026-12-08)

**Scope decision (user, 2026-12-07):** only unit and hero animations are worked on for now - redraw, add, fix.
Signatures, tokens, relics, key moments and UI animations are frozen (last line).

Sources: `docs/ANIMATIONS_PLAN.md` (rule U1 and the work queue), `docs/ANIMATIONS_LORE.md` (what each drawing is),
`docs/rules/R64.md` §64.4 (heroes) and §64.6 (faction unit motion), `docs/ANIMATIONS.md` (tone rule, `/dev` menu),
`docs/ANIMATIONS_FEEDBACK.md` (user inbox). Code: `frontend/src/shared/ui/Unit/factionUnit.ts`,
`frontend/src/shared/ui/Unit/engines.ts`, `frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts`.
Previews: `/dev/units?view=<id>` (ids in `UNIT_VIEWS`, `frontend/src/pages/DevUnitHardwarePage.tsx:1239`),
heroes at `/dev/fx?fx=hero:<key>` (also reachable from the `/dev` list, T-0157).

A hero is one leader card, so it has no version I/II; that column applies to units only.

## 1. Done

### 1.1 Faction unit looks (rule U1)

17 units, versions I and II, live and accepted. That covers every faction unit that replaces a base unit type in
the enabled sources (`base`, `pok`, `codex1-4`, `thunders_edge`): 33 of 33 records, 16 upgrade pairs + the Corsair.
The look is motion only - engine flame, size in the battle window, entrance, shot, aura (`factionUnit.ts:4-11`,
`R64.md:224`); the sprite at rest stays plain.

| Unit (I / II) | Faction | Ticket | `/dev/units` views | Source |
|---|---|---|---|---|
| Super Dreadnought I/II (`l1z1x_dreadnought`) | L1Z1X Mindnet | T-0137 (pilot), T-0138 | `map`, `flight`, `battle`, `all145` | `factionUnit.ts:69`, `engines.ts:33` |
| Letani Warrior I/II (`arborec_infantry`) | Arborec | T-0141, T-0159 | `ground` | `factionUnit.ts:75`, `engines.ts:36` |
| Crimson Legionnaire I/II (`mahact_infantry`) | Mahact Gene-Sorcerers | T-0141, T-0159 | `ground` | `factionUnit.ts:75`, `engines.ts:37` |
| Spec Ops I/II (`sol_infantry`) | Federation of Sol | T-0141, T-0159 | `ground` | `factionUnit.ts:75`, `engines.ts:38` |
| Strike Wing Alpha I/II (`argent_destroyer`) | Argent Flight | T-0142 | `destroyer`, `ddflight` | `factionUnit.ts:93`, `engines.ts:41` |
| Exile I/II (`crimson_destroyer`) | The Crimson Rebellion | T-0142 | `destroyer`, `ddflight` | `factionUnit.ts:93`, `engines.ts:43` |
| Linkship I/II (`ralnel_destroyer`) | Ral Nel Consortium | T-0142 | `destroyer`, `ddflight` | `factionUnit.ts:93`, `engines.ts:45` |
| Floating Factory I/II (`saar_spacedock`) | Clan of Saar | T-0143 | `dock`, `dockflight` | `factionUnit.ts:113`, `engines.ts:49` |
| Dimensional Tear I/II (`cabal_spacedock`) | Vuil'raith Cabal | T-0143 | `dock` | `factionUnit.ts:113` |
| 4X41C "Helios" V1/V2 (`bastion_spacedock`) | The Last Bastion | T-0143 | `dock` | `factionUnit.ts:113` |
| Saturn Engine I/II (`titans_cruiser`) | Titans of Ul | T-0144 | `cruiser`, `all144`, `caflight` | `factionUnit.ts:133`, `engines.ts:54` |
| Corsair (`mentak_cruiser3`, no version) | Mentak Coalition | T-0144 | `cruiser`, `all144`, `caflight` | `factionUnit.ts:133`, `engines.ts:56` |
| Hel-Titan I/II (`titans_pds`) | Titans of Ul | T-0144 | `titan`, `all144`, `cannon` | `factionUnit.ts:148`, `engines.ts:58` |
| Exotrireme I/II (`sardakk_dreadnought`) | Sardakk N'orr | T-0145 | `heavy`, `all145`, `heavyflight`, `heavyrest` | `factionUnit.ts:156`, `engines.ts:62` |
| Prototype War Sun I/II (`muaat_warsun`) | Embers of Muaat | T-0145 | `heavy`, `all145`, `heavyflight`, `heavyrest` | `factionUnit.ts:159`, `engines.ts:64` |
| Advanced Carrier I/II (`sol_carrier`) | Federation of Sol | T-0146 | `cvhcf`, `all146`, `cfflight`, `cfrest` | `factionUnit.ts:180`, `engines.ts:69` |
| Hybrid Crystal Fighter I/II (`naalu_fighter`) | Naalu Collective | T-0146 | `cvhcf`, `all146`, `cfflight`, `cfrest` | `factionUnit.ts:183`, `engines.ts:71` |

Acceptance on record: user verdicts for T-0142, T-0143 and T-0144 (`docs/PROGRESS.md:661`), T-0145 (`:678`) and
T-0146 (`docs/ANIMATIONS_PLAN.md:149-150`). T-0141 is `done` and was refined by T-0159.

### 1.2 Heroes

33 recipes in `HERO_BOARD_FX`, all listed here. 28 are accepted as first drawn; five were redrawn after their
first acceptance (§2): T-0161 (Xxekir Grom, Rin, Conservator Procyon) and T-0162 (Lyra Keen, Ipswitch). Every
hero the engine implements has a recipe - guard `tests/test_hero_board_fx_guard.py` (3 passed, 2026-12-07).
Board effect per `R64.md:42-59`; motif and fit per `docs/ANIMATIONS_LORE.md`.

| Hero | Faction | Status | Source |
|---|---|---|---|
| Letani Miasmiala (`arborechero`) | Arborec | accepted | `heroBoardFx.ts:415` |
| Mirik Aun Sissiri (`argenthero`) | Argent Flight | redrawn T-0133 | `heroBoardFx.ts:525` |
| Lyra Keen (`bastionhero`) | The Last Bastion | redrawn T-0162 | `heroBoardFx.ts:966` |
| It Feeds on Carrion (`cabalhero`) | Vuil'raith Cabal | accepted | `heroBoardFx.ts:620` |
| Homesick Phantom (`crimsonhero`) | The Crimson Rebellion | accepted | `heroBoardFx.ts:940` |
| Ta Zern (`deepwroughthero`) | The Deepwrought Scholarate | accepted | `heroBoardFx.ts:975` |
| Conservator Procyon (`empyreanhero`) | The Empyrean | redrawn T-0161 | `heroBoardFx.ts:740` |
| Sharsiss (`firmamenthero`) | The Firmament | redrawn T-0057 | `heroBoardFx.ts:355` |
| Sharsiss Hollow (`obsidianhero`) | The Obsidian | redrawn T-0057 | `heroBoardFx.ts:377` |
| Riftwalker Meian (`ghosthero`) | Ghosts of Creuss | accepted | `heroBoardFx.ts:661` |
| Harrugh Gefhara (`hacanhero`) | Emirates of Hacan | accepted | `heroBoardFx.ts:453` |
| Rin, the Master's Legacy (`jolnarhero`) | Universities of Jol-Nar | redrawn T-0161 | `heroBoardFx.ts:477` |
| Kuuasi Aun Jalatai (`keleresherokuuasi`) | Council Keleres | accepted | `heroBoardFx.ts:843` |
| Harka Leeds (`keleresheroharka`) | Council Keleres | redrawn T-0057 | `heroBoardFx.ts:867` |
| Odlynn Myrr (`keleresheroodlynn`) | Council Keleres | accepted | `heroBoardFx.ts:891` |
| The Helmsman (`l1z1xhero`) | L1Z1X Mindnet | redrawn T-0057 | `heroBoardFx.ts:557` |
| Darktalon Treilla (`letnevhero`) | Barony of Letnev | redrawn T-0133 | `heroBoardFx.ts:399` |
| Airo Shir Aur (`mahacthero`) | Mahact Gene-Sorcerers | accepted | `heroBoardFx.ts:740` |
| Ipswitch, Loose Cannon (`mentakhero`) | Mentak Coalition | redrawn T-0162 | `heroBoardFx.ts:509` |
| Adjudicator Ba'al (`muaathero`) | Embers of Muaat | accepted | `heroBoardFx.ts:819` |
| The Oracle (`naaluhero`) | Naalu Collective | accepted | `heroBoardFx.ts:606` |
| Hesh and Prit (`naazhero`) | Naaz-Rokha Alliance | accepted | `heroBoardFx.ts:591` |
| UNIT.DSGN.FLAYESH (`nekrohero`) | Nekro Virus | accepted | `heroBoardFx.ts:769` |
| Ahk-Syl Siven (`nomadhero`) | Nomad | accepted | `heroBoardFx.ts:795` |
| Director Nel (`ralnelhero`) | Ral Nel Consortium | redrawn T-0133 | `heroBoardFx.ts:950` |
| Gurno Aggero (`saarhero`) | Clan of Saar | redrawn T-0133 | `heroBoardFx.ts:575` |
| Sh'val, Harbinger (`sardakkhero`) | Sardakk N'orr | accepted | `heroBoardFx.ts:482` |
| Jace X, 4th Air Legion (`solhero`) | Federation of Sol | accepted | `heroBoardFx.ts:427` |
| Ul the Progenitor (`titanshero`) | Titans of Ul | accepted | `heroBoardFx.ts:638` |
| Mathis Mathinus (`winnuhero`) | Winnu | accepted | `heroBoardFx.ts:499` |
| Xxekir Grom (`xxchahero-te`) | Xxcha Kingdom | redrawn T-0161 | `heroBoardFx.ts:559` |
| Dannel of the Tenth (`yinhero`) | Yin Brotherhood | redrawn T-0063 | `heroBoardFx.ts:541` |
| Kyver, Blade and Key (`yssarilhero`) | Yssaril Tribes | accepted | `heroBoardFx.ts:714` |

## 2. To redraw

**0 remain in scope.** The five in-scope heroes were redrawn after their first acceptance - T-0161 (Xxekir Grom,
Rin, Conservator Procyon) and T-0162 (Lyra Keen, Ipswitch) - and are counted done in §1.2. The mech and the
flagship stay excluded by the user (2026-12-07); the four non-unit items stay frozen. Those six rows keep their
original decisions for the record.

| Item | Type | Ticket | In scope now | Planned motif (ANIMATIONS_LORE.md) |
|---|---|---|---|---|
| Lyra Keen (`bastionhero`) | Hero | T-0136 -> T-0162 | done T-0162 | the two Seraph silhouettes or the Bastion crest, no phoenix |
| Ipswitch, Loose Cannon (`mentakhero`) | Hero | T-0136 -> T-0162 | done T-0162 | a wreck's plates pulled across on chains, re-welded in Mentak orange |
| Rin, the Master's Legacy (`jolnarhero`) | Hero | T-0134 -> T-0161 | done T-0161 | a laboratory tank, technology cards swapping through the water |
| Xxekir Grom (`xxchahero-te`) | Hero | T-0134 -> T-0161 | done T-0161 | the dome as an Xxcha shell with growth rings |
| Conservator Procyon (`empyreanhero`) | Hero | T-0135 -> T-0161 | done T-0161 | a leathery wing folding over the frontier token, no eye |
| Watcher (`empyrean_mech`) | Mech (The Empyrean) | T-0135 | no - mech, excluded by user 2026-12-07 | black wing closing over the played card |
| J.N.S. Hylarim (`jolnar_flagship`) | Flagship (Universities of Jol-Nar) | T-0136 | no - flagship, excluded by user 2026-12-07 | the dish firing a three-pronged lance |
| Peace Accords (`abilities:peace_accords`) | Signature (Xxcha) | T-0134 | no - frozen | garden fronds and a shell seal |
| Mageon Implants (`technologies:mi`) | Signature (Yssaril) | T-0134 | no - frozen | cards sliding out of the rival's shadow |
| Sever (`moment:sever`) | Promissory note moment (Crimson) | T-0135 | no - frozen | a crimson shear line cutting the wormhole mouth |
| Munitions Reserves (`abilities:munitions`) | Signature (Letnev) | T-0136 | no - frozen | two spent trade goods turning into two shells |

Other unit notes:

- **T-0160** (`done`, `docs/tickets/T-0160-fleet-entrance-no-pause.md`): every unit's fleet entrance - one
  continuous heavy fly-in straight into the final slot, faction entrances on arrival, no dead pause. From the
  user's 2026-12-07 note in `docs/ANIMATIONS_FEEDBACK.md` ("pewnie dotyczy to wszystkich"). Applies to all 17 units;
  timeline in the ticket's `## Result`, test `frontend/src/domains/battle/fleetEntry.test.tsx`.
- `docs/ANIMATIONS.md` §2 app audit: the unit/hero rows ("Ship flight / unit add-remove", "Space combat",
  "Hero use") have an empty Status column, so no unit or hero row is marked there yet - nothing to act on.

## 3. To add

Excluded by user decision: flagships and mechs (one per faction each - too many).

### 3.1 Faction units

**0 to add.** In the enabled sources there are 103 faction unit records: 36 mechs and 32 flagships (both excluded),
35 others; 2 of those 35 are Ghemina Combat Transport I/II in `assets/data/units/ds.json` - Ghemina has no
faction record in the enabled sources (only under source `ds`), so they belong to no playable faction. The remaining
33 records
(17 unit keys) all have a look (§1.1).

| Faction | In-scope faction units | Look |
|---|---|---|
| Arborec | Letani Warrior I/II | done T-0141 |
| Argent Flight | Strike Wing Alpha I/II | done T-0142 |
| The Crimson Rebellion | Exile I/II | done T-0142 |
| Ral Nel Consortium | Linkship I/II | done T-0142 |
| Clan of Saar | Floating Factory I/II | done T-0143 |
| Vuil'raith Cabal | Dimensional Tear I/II | done T-0143 |
| The Last Bastion | 4X41C "Helios" V1/V2 | done T-0143 |
| Titans of Ul | Saturn Engine I/II, Hel-Titan I/II | done T-0144 |
| Mentak Coalition | Corsair | done T-0144 |
| L1Z1X Mindnet | Super Dreadnought I/II | done T-0137/T-0138 |
| Sardakk N'orr | Exotrireme I/II | done T-0145 |
| Embers of Muaat | Prototype War Sun I/II | done T-0145 |
| Federation of Sol | Advanced Carrier I/II, Spec Ops I/II | done T-0146, T-0141 |
| Naalu Collective | Hybrid Crystal Fighter I/II | done T-0146 |
| Mahact Gene-Sorcerers | Crimson Legionnaire I/II | done T-0141 |
| Letnev, Winnu, Xxcha, Yin, Yssaril, Nekro, Nomad, Hacan, Jol-Nar, Empyrean, The Deepwrought Scholarate, The Firmament, The Obsidian, Keleres | none - only a flagship and/or mechs | - |

### 3.2 Heroes

**0 to add** for the main game. 33 recipes cover every hero the engine implements. Three hero leader records in
the enabled sources have no recipe, and none of them needs a new drawing:

| Hero record | Why it has no recipe |
|---|---|
| `xxchahero` (Xxekir Grom, PoK) | replaced by `xxchahero-te` - user decision 2026-11-16, `src/core/hooks/factions/xxcha.py:80`, RULES 62.9. The `-te` drawing (§2) is the one in the game. |
| `redcreusshero` ("A Tall Stranger", codex4) | identical ability to `crimsonhero`, which shares one drawing; Liberation of Ordian only (T-0072), not the main game. |
| `orlandohero` (F.S.S. Orlando, Bastion) | its ability names the Ordinian system (`assets/data/leaders/pok.json:114-128`); no engine hook and no recipe. Bastion's main-game hero is Lyra Keen. In the main game: ? |

## Totals

| Section | Count |
|---|---|
| Done - faction units | 17 (33 records, 16 pairs + Corsair) |
| Done - heroes | 33 |
| To redraw - in scope | 0 (5 heroes redrawn: T-0161, T-0162; + 1 mech and 1 flagship excluded, + 4 non-unit frozen) |
| To add - faction units | 0 |
| To add - heroes | 0 |

Frozen until further notice: signatures T-0148 (T-0149..T-0152 are merged into it) and other non-unit animations (user, 2026-12-07).