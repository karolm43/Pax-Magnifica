# Faction animations — per-faction decision sheet (2026-12-05)

Tick what to animate, one component per decision. Every faction lists each component that could get an
animation, with the card text quoted from `assets/` and where the animation stands today.

**How to choose.** Tick `[x]` on a line that belongs to the next block of work. `Decision` takes one
word: `keep` (leave it as it is), `redraw` (draw it again), `drop` (delete the animation), `new` (add an
animation). `How it should look` is free text in any language; the orchestrator rewrites it into clear
English for the next sessions and asks the user when it is unclear.

Rules for every drawing (user, 2026-12-04): strength follows the card's effect, never more pieces than
the card moves; colours from `assets/factions/<faction>.png`; real unit sprites in the player's colour;
the hero always has an animation, besides it only the coolest things the faction is known for.

Sources: live recipes and where they fire come from `frontend/src/pages/DevFxPage.catalog.ts` reading
`signatureFx.ts` (`SIGNATURE_FX`), `heroBoardFx.ts` (`HERO_BOARD_FX`, `TIDE_BOARD_FX`, `DIVE_BOARD_FX`,
`ENCORE_BOARD_FX`, `CRIMSON_BOARD_FX`, `RALNEL_BOARD_FX`, `OBSIDIAN_BOARD_FX`, `TOKEN_BOARD_FX`,
`TETHER_BOARD_FX`, `RELIC_BOARD_FX`). Component lists and texts come from `assets/data` through
`assets/enabled_sources.json` (base, pok, codex1–4, thunders_edge only). Motifs of the pending redraws
come from `docs/ANIMATIONS_LORE.md`; verdicts from `T-0043`; the engine facts from `T-0064`. Card texts
are quoted from `assets/` only: a printed window and its effect are joined with a colon, "..." marks a
cut and never an invented word. Every animation can be watched at `/dev/fx`.

## Legend

Every component is five lines: the header (`**Name** · type`, plus `· battle` when it plays in the
battle window), `Card:` (the text quoted from `assets/`), `Now:`, `Decision:` and `How it should look:`.
`redraw` and `drop` are written in `Decision`, not in the status line.

| Mark | Meaning |
|---|---|
| `✅ DONE (T-xxxx)` | redrawn and final — nothing to do |
| `🟢 KEEP (T-0043)` | live, accepted |
| `🔁 REDRAW (T-0043) — planned: <motif>` | decided, waiting for the designer; `— needs a battle version` where it applies |
| `❌ REMOVED (T-xxxx)` | the animation was deleted, the card stays in the game |
| `➕ READY (T-0064) — idea: <idea>` | no animation yet, the engine already sends the facts |
| `⚪ NONE` | no animation; `— idea: …` when an idea was proposed |

## Totals

| Bucket | Count |
|---|---|
| Live animations (main game, original sheet) | 84 (31 signatures, 33 heroes, 4 tokens, 16 moments including the relic) |
| Keep | 52 |
| Redrawn — `done` | 9 (T-0057: 7, T-0063: 2) |
| Waiting for a redraw | 20 (9 heroes, 6 signatures, 5 moments) |
| Removed | 2 (`galvanize`, `miniaturize` in T-0065) |
| Factions without an animation | 0 (all 30 have at least two) |
| Faction sections | 30 (Firmament and Obsidian share one; Keleres has all three heroes) |
| Not in the main game | 1 hero key: `redcreusshero` "A Tall Stranger", Liberation of Ordian (T-0072) |
| Relics | 24 in the enabled sources, 1 with an animation (Stellar Converter) |
| Components on the sheet | 390 — 366 faction components + 24 relics; 86 with an animation (84 live + 2 removed), 6 ready for a drawing (T-0064), 304 without |

Why 34 hero keys in the code for 30 factions: base 17 + PoK 7 = 24; Keleres has three heroes (+3);
Thunder's Edge has five factions (+5); Obsidian, the flipped side of Firmament, has its own hero (+1);
and `redcreusshero` "A Tall Stranger" (`assets/data/leaders/pok.json:100`, source `codex4`) is the
Crimson hero "Homesick Phantom" (`assets/data/leaders/te_leaders.json:135`) under a second printing:
identical ability text, both sources enabled. 34 keys, 33 drawings, because the two printings share one
effect.

User decision 2026-12-05: "A Tall Stranger" belongs to the Liberation of Ordian scenario, not the main
game. Its line is gone from this sheet and its recipe is excluded until that mode is added (T-0072),
although the key stays in `HERO_BOARD_FX`. So 33 hero keys count for the main game, one drawing each,
and the 34th returns with Liberation of Ordian.

## Decisions so far

User answers of 2026-12-05, rewritten for the next sessions after a round of questions. The faction
sections below hold the same answers line by line; this list is the index.

### Shared rules from the user's answers

- **U1 — faction units.** Every ticked faction unit upgrade gets a unit look and a battle effect for both
  versions: version I has its own look and its own shot effect in the battle window; version II looks
  clearly upgraded and has a stronger effect. Both on the map and in the battle window.
  - *How (user, 2026-12-05):* the look is **physical hardware on the hull**, not glow or motion — extra
    gun barrels, armour plates, antennae, fins, pods. Drawn as SVG parts layered over the existing unit
    sprite (`shared/ui/Unit.tsx` already stacks overlays: decals, damage marker, galvanize marker), anchored
    per base unit type like `shared/ui/Unit/engines.ts`. The sprite sheets are **not** redrawn: they are one
    sheet per player colour, shared by every faction. Parts are tinted to match the player's colour
    and the faction palette (`assets/factions/<faction>.png`), chunky enough to read at map size. Version II
    adds more or bigger hardware than version I. Motion stays only in the battle shot effect.
  - *Pilot first (orchestrator's proposal, not yet confirmed by the user):* one unit, judged by the user,
    before the other seven.
  - *Pilot verdict (user, 2026-12-06, on T-0137):* rejected — the flat vector parts (solid black/grey plates,
    thin antennae with dots) do not match the style of the raster unit sprites and stand out too much. The
    look must **not stand out from the sprite style**. First try hardware that is sprite-native (same texture,
    shading and white sticker outline as the sprite); if that cannot be made to blend in, drop the parts and
    tell versions apart with **scale, engine colour and animation** instead. Rework: T-0138.
  - *Shots and scope (user, 2026-12-06):* every faction unit has its own shot effect, different from every
    other unit's (the T-0137 plasma bolts may stay for the Super Dreadnought). Every faction unit must stand
    out — the user wants all of them covered, not only the eight ticked below (list being checked).
    "Faction unit" here = a faction unit that replaces a base unit type (I and II). Flagships and mechs are
    out of U1: they already differ per faction.
  - *Final "how" (user, 2026-12-06, after T-0138 stills):* no hull parts and no scale — sprite-native parts
    looked good on the Super Dreadnought but cannot work for every unit (infantry, fighters, PDS, docks). Every
    faction unit, I and II, is told apart by **motion only**: its own engine look (colour, length, flicker), its
    own shot effect, and optionally a special entrance (arriving in battle / on the map flight) or a special
    effect in the battle window. The sprite at rest on the map stays the plain sprite. This replaces the
    "physical hardware" how above.
  - *Widened (user, 2026-12-06, same day):* size may differ after all, and any effect that is not part of the
    hull is welcome — auras, shots fired from unexpected points (not from the hull's own guns), distinctive
    movement animations. The designer is asked to invent something striking per unit, still in the existing
    battle fx grammar and within the drawing rules at the top.
  - *PAX (user, 2026-12-06):* PAX has nothing to do with U1 — the same units get the same animations; no
    separate PAX unit animations.

### Work queue (2026-12-06 evening)

53 animations left: 16 U1 faction units (15 + The Table's Grace; the Super Dreadnought is done), 22 other
`new` items, 15 redraws. Backend notes first (builder), then designer tickets one at a time.

Before picking the next ticket, read the `Nowe` section of `docs/ANIMATIONS_FEEDBACK.md`: open entries become
tickets first. Triage (entry -> ticket draft) is done by a DeepSeek worker (scribe/explore); only the visual fix
runs on an Opus designer.

| Ticket | Owner | Content |
|---|---|---|
| T-0139 | builder | engine notes for 10 gap items (Bastion, Empyrean, Keleres, Letnev, Mahact, Muaat, Naaz-Rokha) |
| T-0140 | builder | engine notes for 6 gap items + check of 5 items without a usable note (Titans, Winnu, Yin, relics, Naalu, Nomad, Cabal) |
| T-0141 | designer | U1 infantry: Letani Warrior, Crimson Legionnaire, Spec Ops |
| T-0142 | designer | U1 destroyers: Strike Wing Alpha, Exile, Linkship |
| T-0143 | designer | U1 space docks: Floating Factory, Dimensional Tear, 4X41C "Helios" |
| T-0144 | designer | U1 Titans + Mentak: Saturn Engine, Hel-Titan, Corsair (The Table's Grace) |
| T-0145 | designer | U1 heavy: Exotrireme, Prototype War Sun — done 2026-12-07 |
| T-0146 | designer | U1 carrier + fighter: Advanced Carrier, Hybrid Crystal Fighter — done 2026-12-07 |
| T-0147 | designer | Galvanize, Proxima Targeting VI, Vortex, Al'raith Ix Ianovar |
| T-0148 | designer | parked; holds all 18 items of the former T-0148..T-0152: Dark Pact, Blood Pact, I.I.H.Q. Modernization, Gravleash Maneuvers |
| - (T-0148) | designer | Starlancer, Il Na Viroset, Stellar Genesis, Absolute Synergy |
| - (T-0148) | designer | Telepathic, Memoria I, Terraform, Blood Ties |
| - (T-0148) | designer | Lazax Gate Folding, Devotion, Yin Ascendant |
| - (T-0148) | designer | relics: Shard of the Throne, The Obsidian, The Silver Flame |
| T-0133..T-0136 | designer | the 15 redraws (already written) |
- **P1 — ticked without a description.** A ticked line with no description is `new`; the designer
  proposes the look under the drawing rules at the top. Where `Now` already holds an idea, start from it.
- **Removed stays removed.** `drop` on a line that is already `❌ REMOVED` means no animation, nothing to do.

### Done — accepted by the user 2026-12-07

- T-0145 U1 heavy: Exotrireme I/II, Prototype War Sun I/II. Rows pasted into `docs/rules/R64.md` §64.6 and
  `docs/ANIMATIONS_LORE.md`.
- T-0155 Galvanize standard: bigger, on ground forces and on ships, the pennant bearing the Last Bastion emblem.
- T-0156 Proxima Targeting VI roll facts: each roll's `target` (`own` / `enemy`) and `cancelled` come from the
  engine; an old save keeps the label/dice guess.
- T-0157 `/dev` menu: every animation preview in one clickable list, with a "Back to /dev" link on each page, and
  a guard test that fails when a new `view` / `show` branch is missing from the lists.
- **Every animation can be previewed at `http://localhost:5173/dev`** (dev server only): one card per faction-unit
  view (I / II, entrance, unit looks) and one per battle scene. No query parameters to remember.
- T-0146 U1 carrier + fighter: Advanced Carrier I/II, Hybrid Crystal Fighter I/II. Rows pasted into `docs/rules/R64.md`
  §64.6 and `docs/ANIMATIONS_LORE.md`; the crystal-fighter and drop-pod sounds came in T-0159.
- T-0158 `/dev/units` replay: a per-mount nonce on every `entryKey` (a fixed key made `BattleFleet` skip the
  entrance for the rest of the tab), one bolt per showcased ship in every dev salvo, and a Replay chip.
- T-0159: the T-0141 infantry II halos now show on the map badge (static), and the Hybrid Crystal Fighter and the
  Advanced Carrier II drop pod have their own sounds; no other shot sound changed.

### Open follow-ups

- `frontend/src/pages/DevSceneFxPage.tsx` has the same fixed arrival key (`entryKey={`dev-${align}`}`) but also
  hardcodes `skipEntry`, so its fleet entrance never plays. Found in T-0158 `## Result`; not ticketed.

### Next block — `new` (39)

| Faction | Component | Look |
|---|---|---|
| Arborec | Letani Warrior II (`lw2`) | U1, I and II |
| Argent | Strike Wing Alpha II (`swa2`) | U1, I and II |
| Bastion | 4X41C "Helios" V2 (`helios2`) | U1, I and II |
| Bastion | Galvanize | galvanized units look different in battle, own effect from the lore |
| Bastion | Proxima Targeting VI (`proxima`) | Harrow-style bombardment shots at your own ground forces; galvanized units cancel hits |
| Cabal | Dimensional Tear II (`dt2`) | U1, I and II (the Dimensional Tear token stays) |
| Cabal | Vortex (`vtx`) | P1, start from the `Now` idea |
| Cabal | Al'raith Ix Ianovar (`cabalbt`) | its own Fracture entry, not the generic one |
| Crimson | Exile II (`exile2`) | U1, I and II |
| Empyrean | Dark Pact | simple animation on the note in hand |
| Empyrean | Blood Pact | simple animation on the note in hand |
| Keleres | I.I.H.Q. Modernization (`keleresbt`) | P1 |
| L1Z1X | Super Dreadnought II (`sdn2`) | U1, I and II |
| Letnev | Gravleash Maneuvers (`letnevbt`) | P1 |
| Mahact | Crimson Legionnaire II (`cl2`) | U1, I and II |
| Mahact | Starlancer | P1 |
| Mahact | Il Na Viroset | P1 |
| Mentak | The Table's Grace (`mentakbt`) | Cruiser II carrying the card: new look and battle effect |
| Muaat | Prototype War Sun II (`pws2`) | U1, I and II |
| Muaat | Stellar Genesis (`muaatbt`) | P1 |
| Naalu | Hybrid Crystal Fighter II (`hcf2`) | U1, I and II |
| Naalu | Telepathic | P1 |
| Naaz-Rokha | Absolute Synergy (`naazbt`) | P1 |
| Nomad | Memoria I | P1 |
| Ral Nel | Linkship II (`linkship2`) | U1, I and II |
| Saar | Floating Factory II (`ffac2`) | U1, I and II |
| Sardakk | Exotrireme II (`exo2`) | U1, I and II; the live sacrifice animation stays |
| Sol | Advanced Carrier II (`ac2`) | U1, I and II |
| Sol | Spec Ops II (`so2`) | U1, I and II |
| Titans | Hel-Titan II (`ht2`) | U1, I and II |
| Titans | Saturn Engine II (`se2`) | U1, I and II |
| Titans | Terraform | P1 |
| Winnu | Blood Ties | P1 |
| Winnu | Lazax Gate Folding (`lgf`) | alpha + beta marks on the system, connections via `WormholeLinkLayer` |
| Yin | Devotion | the ship flies straight into the enemy ship and hits it |
| Yin | Yin Ascendant (`yinbt`) | show which alliance ability was received |
| Relics | Shard of the Throne | P1 |
| Relics | The Obsidian | P1 |
| Relics | The Silver Flame | P1 |

### `drop`

**2026-12-25, T-0949.** The user accepted all eleven drawings and restored eight effects: The Icon, Sundered,
Subatomic Splicer, Ahk Ravin, Visionaria Select, Neural Parasite (Obsidian), Seethe and Nanomachines. This
overrides earlier drop decisions for these eight only.

### Sheet corrections (2026-12-05)

- Keleres: the faction tech line showed I.I.H.Q. Modernization (`iihq`); with Thunder's Edge it is
  Executive Order (`executiveorder`). The line is replaced; user, 2026-12-05: Executive Order gets no animation.
- Muaat: Prototype War Sun I is Muaat's own unit (`muaat_warsun`), not the base war sun.

## Arborec

- [ ] **Mitosis** · Ability
  - Card: "At the start of the status phase: Place 1 infantry from your reinforcements on any planet you control."
  - Now: 🟢 KEEP (T-0043) (plays on a planet you control)
  - Decision:
  - How it should look:
- [ ] **Bioplasmosis (`bio`)** · Faction tech
  - Card: "At the end of the status phase, you may remove any number of infantry ... and place them on ... planets ... in the same or adjacent systems."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Letani Warrior II (`lw2`)** · Faction tech
  - Card: Unit upgrade — "Cost 1(x2), Combat 7 ... After this unit is destroyed, roll 1 die. If the result is 6 or greater..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Letani Warrior I and II.
- [ ] **Duha Menaimon** · Flagship
  - Card: "After you activate this system, you may produce up to 5 units in this system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Letani Behemoth** · Mech
  - Card: "DEPLOY: When you would use your Mitosis faction ability, you may replace 1 of your infantry with 1 mech..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Letani Miasmiala** · Hero
  - Card: "ACTION: Produce any number of units in any number of systems that contain 1 or more of your ground forces."
  - Now: 🟢 KEEP (T-0043) (plays after the production decision, when the player knows what grew)
  - Decision:
  - How it should look:
- [ ] **Dirzuga Rophal** · Commander
  - Card: "After another player activates a system that contains 1 or more of your units that have PRODUCTION: You may produce 1 unit..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Letani Ospha** · Agent
  - Card: "ACTION: Exhaust this card and choose a player's non-fighter ship; that player may replace that ship with one..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Stymie** · Promissory note
  - Card: "After another player moves ships into a system that contains 1 or more of your units: You may place 1 command token..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Psychospore (`arborecbt`)** · Breakthrough
  - Card: "ACTION: Exhaust this card to remove a command token from a system that contains 1 or more of your infantry..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:3` (faction block).

## Argent

- [ ] **Zeal** · Ability
  - Card: "You always vote first during the agenda phase. When you cast at least 1 vote, cast 1 additional vote for each player..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Raid Formation** · Ability · battle
  - Card: "for each hit produced in excess of your opponent's fighters, choose 1 of your opponent's ships that has SUSTAIN DAMAGE to become damaged."
  - Now: ✅ DONE (T-0057)
  - Decision:
  - How it should look:
- [ ] **Aerie Hololattice (`ah`)** · Faction tech
  - Card: "Other players cannot move ships through systems that contain your structures..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Strike Wing Alpha II (`swa2`)** · Faction tech
  - Card: "ANTI-FIGHTER BARRAGE 6(x3) ... each result of 9 or 10 also destroys 1 of your opponent's infantry in the space area..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Strike Wing Alpha I and II.
- [ ] **Quetzecoatl** · Flagship
  - Card: "Other players cannot use space cannon against your ships in this system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Aerie Sentinel** · Mech
  - Card: "This unit does not count against capacity if it is being transported..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Mirik Aun Sissiri** · Hero
  - Card: "ACTION: Move any number of your ships from any systems to any number of other systems that contain 1 of your command tokens..."
  - Now: 🔁 REDRAW (T-0043) — planned: a flock of ships swirling as one and settling on each command token (the DNA helix is a pun on "Helix Protocol"; the Shikrai are birds)
  - Decision:
  - How it should look:
- [ ] **Trrakan Aun Zulok** · Commander
  - Card: "When 1 or more of your units make a roll for a unit ability: You may choose 1 of those units to roll 1 additional die."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Trilossa Aun Mirik** · Agent
  - Card: "When a player produces ground forces in a system: You may exhaust this card; that player may place those units on any planets they control..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Strike Wing Ambuscade** · Promissory note
  - Card: "When 1 or more of your units make a roll for a unit ability: Choose 1 of those units to roll 1 additional die."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Wing Transfer (`argentbt`)** · Breakthrough
  - Card: "When you activate a system that contains only your units, you may place command tokens from your reinforcements into any systems adjacent..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/pok.json:3` (faction block).

## Bastion

- [ ] **Liberate** · Ability
  - Card: "When you gain control of a planet: Ready that planet if it contains a number of your infantry equal to or greater than its resource value; otherwise place 1 infantry."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [x] **Galvanize** · Ability
  - Card: "Galvanized units roll 1 additional die for combat rolls and unit abilities..."
  - Now: ❌ REMOVED (T-0065) (the galvanize-token moment was an electricity pun; the ability itself is untouched)
  - Decision: new
  - How it should look: Galvanized units look different in the battle window and have their own battle effect, drawn from the Bastion lore. Not the removed electricity pun (T-0065).
- [ ] **Phoenix Standard** · Ability
  - Card: "At the end of combat: You may galvanize 1 of your units that participated."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Proxima Targeting VI (`proxima`)** · Faction tech
  - Card: "Cancel 1 hit produced by BOMBARDMENT rolls made against your ground forces for each of your galvanized units present."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Battle window: show the incoming BOMBARDMENT shots in the style planned for the L1Z1X Harrow (targeting lines from orbit), but aimed at your own ground forces, and show your galvanized units cancelling the hits. Same family as Harrow, visibly different.
- [x] **4X41C "Helios" V2 (`helios2`)** · Faction tech
  - Card: "This unit's PRODUCTION value is equal to 4 more than the resource value of this planet."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers 4X41C "Helios" V1 and V2.
- [ ] **The Egeiro** · Flagship
  - Card: "Apply +1 to the result of each of this unit's combat rolls for each non-home system that contains a planet you control."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **A3 Valiance** · Mech
  - Card: "When this unit is destroyed, if it was galvanized, galvanize up to 3 of your infantry in its system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Lyra Keen** · Hero
  - Card: "When one of your galvanized units is destroyed ... roll 1 die for each unit in its system that belongs to another player ... destroy that unit."
  - Now: 🔁 REDRAW (T-0043) — planned: the two Seraph silhouettes or the Bastion crest instead of the bird — needs a battle version (it fires when a unit dies in combat)
  - Decision:
  - How it should look:
- [ ] **Nip and Tuck** · Commander
  - Card: "At any time: Your action cards cannot be canceled by 'Sabotage' action cards. The Nekro Virus cannot place assimilator tokens on your components."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dame Briar** · Agent
  - Card: "When a player's unit is destroyed: You may exhaust this card to galvanize another of that player's units..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Raise the Standard** · Promissory note
  - Card: "At the end of a combat: Galvanize 1 of your units that participated."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **The Icon (`bastionbt`)** · Breakthrough
  - Card: "When you produce ships, you may exhaust this card to place those ships in a system that contains 1 of your command tokens, at least 1 of your ground forces..."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: The new squadron rallies to the white iron standard on the destination spire.

Asset paths: `assets/data/factions/te_factions.json:3` (faction block).

## Cabal

- [ ] **Devour** · Ability · battle
  - Card: "Capture your opponent's non-structure units that are destroyed during combat."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Amalgamation** · Ability
  - Card: "When you produce a unit, you may return 1 captured unit of that type to produce that unit without spending resources."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Riftmeld** · Ability
  - Card: "When you research a unit upgrade technology, you may return 1 captured unit of that type to ignore all of that technology's prerequisites."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Dimensional Tear II (`dt2`)** · Faction tech
  - Card: "PRODUCTION 7. This system is a gravity rift; your ships do not roll for this gravity rift..."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Dimensional Tear I and II.
- [x] **Vortex (`vtx`)** · Faction tech
  - Card: "ACTION: Exhaust this card to choose another player's non-structure unit in a system that is adjacent to 1 or more of your space docks. Capture 1 unit of that type..."
  - Now: ➕ READY (T-0064) — idea: the Cabal's dark maw opens over the system and one rival sprite is pulled in (recommended, map)
  - Decision: new
  - How it should look: The designer proposes it (rule P1). Start from the idea in `Now`.
- [ ] **The Terror Between** · Flagship
  - Card: "Capture all other non-structure units that are destroyed in this system, including your own."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Reanimator** · Mech
  - Card: "When your infantry on this planet are destroyed, place them on your faction sheet; those units are captured."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **It Feeds on Carrion** · Hero
  - Card: "ACTION: Each other player rolls a die for each of his non-fighter ships that are in or adjacent to a system that contains a dimensional tear..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **That Which Molds Flesh** · Commander
  - Card: "When you produce fighter or infantry units: Up to 2 of those units do not count against your PRODUCTION limit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Stillness of Stars** · Agent
  - Card: "After another player replenishes commodities: You may exhaust this card to convert their commodities to trade goods and capture 1 unit..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Crucible** · Promissory note
  - Card: "After you activate a system: Your ships do not roll for gravity rifts during this movement..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Al'raith Ix Ianovar (`cabalbt`)** · Breakthrough
  - Card: "This breakthrough causes The Fracture to enter play without a roll, if it is not already in play."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Its own animation for The Fracture entering play through this breakthrough (no roll), different from the generic `fracture` key moment.

Asset paths: `assets/data/factions/pok.json:39` (faction block).

## Creuss

- [ ] **Quantum Entanglement** · Ability
  - Card: "You treat all systems that contain either an alpha or beta wormhole as adjacent to each other..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Slipstream** · Ability
  - Card: "During your tactical actions: Apply +1 to the move value of each of your ships that starts its movement in your home system..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Creuss Gate** · Ability
  - Card: "place the Creuss Gate (tile 17) where your home system would normally be placed. The Creuss Gate system is not a home system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dimensional Splicer (`ds`)** · Faction tech · battle
  - Card: "At the start of space combat in a system that contains a wormhole and 1 or more of your ships, you may produce 1 hit..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Wormhole Generator (`wg`)** · Faction tech
  - Card: "ACTION: Exhaust this card to place or move a Creuss wormhole token into either a system that contains a planet you control..."
  - Now: ⚪ NONE (the token it places is the animation — see the four wormhole token lines below)
  - Decision:
  - How it should look:
- [ ] **Wormhole token alpha (`creussalpha`)** · Token
  - Card: "place or move a Creuss wormhole token into ... a system that contains a planet you control" (Wormhole Generator)
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Wormhole token beta (`creussbeta`)** · Token
  - Card: Same trigger, beta wormhole.
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Wormhole token gamma (`creussgamma`)** · Token
  - Card: Same trigger, gamma wormhole.
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Wormhole token delta (`whdelta`)** · Token
  - Card: "This ship's system contains a delta wormhole." (Hil Colish)
  - Now: 🟢 KEEP (T-0043) (moves with the flagship)
  - Decision:
  - How it should look:
- [ ] **Hil Colish** · Flagship
  - Card: "This ship's system contains a delta wormhole. During movement, this ship may move before or after your other ships."
  - Now: ⚪ NONE (the delta token is the animation)
  - Decision:
  - How it should look:
- [ ] **Icarus Drive** · Mech
  - Card: "After any player activates a system, you may remove this unit from the game board to place or move a Creuss wormhole token into this system."
  - Now: ⚪ NONE (the placed token is the animation)
  - Decision:
  - How it should look:
- [ ] **Riftwalker Meian** · Hero
  - Card: "ACTION: Swap the positions of any 2 non-Fracture systems that contain wormholes or your units..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Sai Seravus** · Commander
  - Card: "After your ships move: For each ship that has a capacity value and moved through 1 or more wormholes, you may place 1 fighter..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Emissary Taivra** · Agent
  - Card: "After a player activates a system that contains a non-delta wormhole: ... that system is adjacent to all other systems that contain a wormhole..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Creuss Iff** · Promissory note
  - Card: "At the start of your turn during the action phase: Place or move a Creuss wormhole token..."
  - Now: ⚪ NONE (the placed token is the animation)
  - Decision:
  - How it should look:
- [ ] **Particle Synthesis (`ghostbt`)** · Breakthrough
  - Card: "Each wormhole in a system that contains your ships gains PRODUCTION 1 as if it were a unit you control."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:66` (faction block).

## Crimson

- [x] **Sundered** · Ability
  - Card: "You cannot use wormholes other than epsilon wormholes. Other players' units that move or are placed into your home system are destroyed."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: The home border tears intruding units into red static.
- [ ] **Incursion** · Ability
  - Card: "When you activate a system that contains a breach, you may flip that breach; systems that contain active breaches are adjacent."
  - Now: ⚪ NONE (animated as the four breach moments below)
  - Decision:
  - How it should look:
- [ ] **The Sorrow** · Ability
  - Card: "place The Sorrow (tile 94) where your home system would be placed, and place an inactive breach in it."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Subatomic Splicer (`subatomic`)** · Faction tech
  - Card: "When one of your ships is destroyed, you may produce a ship of the same type at a space dock in your home system."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: The confirmed replacement ship emerges through the breach over the home dock.
- [x] **Exile II (`exile2`)** · Faction tech
  - Card: "ANTI-FIGHTER BARRAGE 6 (x3). At the end of any player's combat ... you may place 1 active or inactive breach in that system."
  - Now: ⚪ NONE (the breach token is the animation)
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Exile I and II.
- [ ] **Quietus** · Flagship
  - Card: "While this unit is in a system that contains an active breach, other players' units in systems with active breaches lose all of their unit abilities."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Revenant** · Mech
  - Card: "DEPLOY: During the 'Commit Ground Forces' step ... in a system that contains an active breach, you may commit 1 mech..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Homesick Phantom (`crimsonhero`)** · Hero
  - Card: "When you produce ships, you may place any of those ships onto this card. At the start of a space combat, you may purge this card..."
  - Now: 🟢 KEEP (T-0043) (one drawing; the codex4 printing "A Tall Stranger" is Liberation of Ordian only (T-0072) and is not in this sheet)
  - Decision:
  - How it should look:
- [x] **Ahk Ravin** · Agent
  - Card: "ACTION: Exhaust this card to choose 1 player. That player may swap the position of 2 of their ships in any systems..."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: The ships exchange positions with degraded red echoes in their wake.
- [ ] **Ahk Siever** · Commander
  - Card: "At the end of a combat between any players: Gain 1 commodity or convert 1 of your commodities to a trade good."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Sever** · Promissory note
  - Card: "ACTION: ... place the sever token in a system that contains your units; wormholes in that system have no effect during movement."
  - Now: 🔁 REDRAW (T-0043) — planned: a crimson shear line cutting the wormhole mouth (the straight blade was a pun and belongs to the Obsidian)
  - Decision:
  - How it should look:
- [ ] **Resonance Generator (`crimsonbt`)** · Breakthrough
  - Card: "ACTION: Exhaust this card to flip any breach or place an active breach in a non-home system that contains your units."
  - Now: ⚪ NONE (the breach token is the animation)
  - Decision:
  - How it should look:
- [ ] **Breach token — open (`breachopen`)** · Moment
  - Card: "place an inactive breach in it" (Incursion, The Sorrow)
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Breach token — ignite (`breachignite`)** · Moment
  - Card: "you may flip that breach; systems that contain active breaches are adjacent" (Incursion)
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Breach token — quiet (`breachquiet`)** · Moment
  - Card: The breach flips back and the fire dies.
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Breach token — seal (`breachseal`)** · Moment
  - Card: "any player with ships in a system that contains an active breach may remove that breach" (Incursion)
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/te_factions.json:242` (faction block).

## Deepwrought

- [ ] **Research Team** · Ability
  - Card: "When ground forces are committed: If your units on that planet are not already coexisting, you may choose for your units to coexist."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Oceanbound** · Ability
  - Card: "When your units begin coexisting on a planet: gain an ocean card and ready it."
  - Now: 🟢 KEEP (T-0043) (plays as the `tide` moment: the water rises where coexistence begins)
  - Decision:
  - How it should look:
- [ ] **Hydrothermal Mining (`hydrothermal`)** · Faction tech
  - Card: "At the start of the status phase, gain 1 trade good for each ocean card in play."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Radical Advancement (`radical`)** · Faction tech
  - Card: "At the start of the status phase, you may replace one of your non-unit upgrade technologies with a technology of the same color..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **D.W.S. Luminous** · Flagship
  - Card: "This ship can move through systems that contain your units ... apply +1 to its move value for each of those systems."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Eanautic** · Mech
  - Card: "When another player activates this system, if this unit is coexisting, you may move it and any of your infantry ... to a planet you control in your home system."
  - Now: 🟢 KEEP (T-0043) (plays as the `dive` moment)
  - Decision:
  - How it should look:
- [ ] **Ta Zern** · Hero
  - Card: "ACTION: Purge this card and a non-unit upgrade technology you own ... each player that purged a technology they owned researches another technology."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Aello** · Commander
  - Card: "When another player spends resources to research a technology: That player may reduce the cost by 1..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Doctor Carrina** · Agent
  - Card: "When another player researches a technology: You may exhaust this card to allow that player to ignore 1 prerequisite..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Share Knowledge** · Promissory note
  - Card: "ACTION: Place this card faceup in your play area and gain 1 non-faction, non-unit upgrade technology..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Visionaria Select (`deepwroughtbt`)** · Breakthrough
  - Card: "ACTION: Exhaust this card to allow each other player to spend 3 trade goods and give you 1 promissory note."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: The archive surfaces for payment. Send a plate only for research and keep a twin only for an owner gain.

Asset paths: `assets/data/factions/te_factions.json:70` (faction block).

## Empyrean

- [ ] **Voidborn** · Ability
  - Card: "Nebulae do not affect your ships' movement."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Aetherpassage** · Ability
  - Card: "After a player activates a system: You may allow that player to move their ships through systems that contain your ships."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dark Whispers** · Ability
  - Card: "During setup, take the additional Empyrean faction promissory note; you have 2 faction promissory notes."
  - Now: ⚪ NONE (both notes are listed below)
  - Decision:
  - How it should look:
- [ ] **Voidwatch (`vw`)** · Faction tech
  - Card: "After a player moves ships into a system that contains 1 or more of your units, they must give you 1 promissory note from their hand, if able."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Aetherstream (`as`)** · Faction tech
  - Card: "After you or one of your neighbors activates a system that is adjacent to an anomaly, you may apply +1 to the move value..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dynamo** · Flagship
  - Card: "After any player's unit in this system or an adjacent system uses SUSTAIN DAMAGE, you may spend 2 influence to repair that unit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Watcher** · Mech · battle
  - Card: "You may remove this unit from a system that contains or is adjacent to another player's units to cancel an action card played by that player."
  - Now: 🔁 REDRAW (T-0043) — planned: the black wing closing over the played card until it turns to dust (has a map and a battle version; the eye is the Obsidian's emblem, the Empyrean are faceless)
  - Decision:
  - How it should look:
- [ ] **Conservator Procyon** · Hero
  - Card: "ACTION: Place 1 frontier token in each system that does not contain any planets ... explore each frontier token that is in a system that contains 1 or more of your ships."
  - Now: 🔁 REDRAW (T-0043) — planned: a leathery wing folding over the frontier token, no eye (the mist and the frontier token stay)
  - Decision:
  - How it should look:
- [ ] **Xuange** · Commander
  - Card: "After another player moves ships into a system that contains 1 of your command tokens: You may return that token to your reinforcements."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Acamar** · Agent
  - Card: "After a player moves ships into a system that does not contain any planets: You may exhaust this card; that player gains 1 command token."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Dark Pact** · Promissory note
  - Card: "When you give a number of commodities to the Empyrean player equal to your maximum commodity value, you each gain 1 trade good."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: A simple animation on the note in the hand when it triggers.
- [x] **Blood Pact** · Promissory note
  - Card: "When you and the Empyrean player cast votes for the same outcome, cast 4 additional votes for that outcome."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: A simple animation on the note in the hand when it triggers.
- [ ] **Void Tether (`empyreanbt`)** · Breakthrough
  - Card: "you may place or move 1 of your void tether tokens onto a border that system shares with another system..."
  - Now: 🟢 KEEP (T-0043) (plays as the `tether` moment)
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/pok.json:76` (faction block).

## Firmament and Obsidian

One section: the Firmament flips into the Obsidian mid-game, the two share the plots and the sword, and
each side has its own hero.

- [ ] **Plots Within Plots** · Ability (Firmament)
  - Card: "place a facedown plot card into your play area with that player's control token on it."
  - Now: 🟢 KEEP (T-0043) (which plot never shows)
  - Decision:
  - How it should look:
- [ ] **Puppets of the Blade** · Ability (Firmament)
  - Card: "ACTION: Purge The Firmament's faction sheet, leaders, planet cards, and promissory note. Then, gain all of the faction components for The Obsidian."
  - Now: ⚪ NONE (the flip itself; the Obsidian's own effects cover what happens after)
  - Decision:
  - How it should look:
- [ ] **Planesplitter (Firmament) (`planesplitter-firm`)** · Faction tech
  - Card: "When you gain this card, put The Fracture into play. Flip this card if the Obsidian faction is in play."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Neural Parasite (Firmament) (`parasite-firm`)** · Faction tech
  - Card: "At the start of the status phase, you may place 1 infantry from your reinforcements on a planet you control in your home system."
  - Now: ⚪ NONE (the Obsidian side of the card is animated below)
  - Decision:
  - How it should look:
- [ ] **Heaven's Eye** · Flagship (Firmament)
  - Card: "If the active system contains units that belong to a player who has a control token on 1 of your plots..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Viper EX-23** · Mech (Firmament)
  - Card: "When ground forces are committed to this planet, you may choose for your units to coexist..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Sharsiss** · Hero (Firmament)
  - Card: "ACTION: Place 1 of your plot cards in play with any other player's control token on it..."
  - Now: ✅ DONE (T-0057) (the serpent is a Druaa, the sword is the Obsidian)
  - Decision:
  - How it should look:
- [ ] **Captain Aroz** · Commander (Firmament)
  - Card: "At any time: You may treat planets in systems that contain your ships as if you controlled them for the purpose of scoring secret objectives."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Myru Vos** · Agent (Firmament)
  - Card: "When a player moves ships: You may exhaust this card; if you do, SPACE CANNON cannot be used against those ships."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Black Ops** · Promissory note (Firmament)
  - Card: "The Firmament may place 1 facedown plot card in their play area with your control token on it."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Sowing (`firmamentbt`)** · Breakthrough (Firmament)
  - Card: "you may place up to 3 of your trade goods on this card. Flip this card if you become the Obsidian faction."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Nocturne** · Ability (Obsidian)
  - Card: "This faction cannot be chosen during setup."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Blade's Orchestra** · Ability (Obsidian)
  - Card: "Flip your home system, double-sided faction components, and all of your in-play plot cards. Then, ready Cronos Hollow and Tallin Hollow..."
  - Now: 🟢 KEEP (T-0043) (plays as the `orchestra` moment)
  - Decision:REDRAW 
  - How it should look: IT'S THE MOST IMPORTANT ACCION FIRMAMENT PLAYER COULD DO WE NEED TO MAKE IT SIGNIFICATNT
- [ ] **Marionettes** · Ability (Obsidian)
  - Card: "The player or players whose control tokens are on each plot card are the puppeted players for that plot."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Planesplitter (Obsidian) (`planesplitter-obs`)** · Faction tech
  - Card: "At the start of your strategic actions, you may move an ingress token into a system that contains or is adjacent to your units."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Neural Parasite (Obsidian) (`parasite-obs`)** · Faction tech
  - Card: "At the start of your turn, destroy 1 of another player's infantry in or adjacent to a system that contains your infantry."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: A filament invades the rival infantry from a friendly shadow; a survivor remains standing.
- [ ] **Heaven's Hollow** · Flagship (Obsidian)
  - Card: No printed ability (`te_units.json:275`) — the flipped side of Heaven's Eye.
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Viper Hollow** · Mech (Obsidian)
  - Card: "If this unit was coexisting when this card flipped to this side, gain control of its planet..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Sharsiss Hollow** · Hero (Obsidian)
  - Card: "ACTION: Ready all of your planets. Then, purge this card."
  - Now: ✅ DONE (T-0057)
  - Decision:
  - How it should look:
- [ ] **Aroz Hollow** · Commander (Obsidian)
  - Card: "At any time: Apply +1 to the result of each of your units' combat rolls in The Fracture."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Vos Hollow** · Agent (Obsidian)
  - Card: "When a player's ship is destroyed during any combat: You may exhaust this card..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Malevolency** · Promissory note (Obsidian)
  - Card: "Spend 1 influence to give this card to one of your neighbors; you can use this ability even if you are the Obsidian player."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Reaping (`obsidianbt`)** · Breakthrough (Obsidian)
  - Card: "Place 1 trade good from the supply onto this card each time you win a combat against a puppeted player."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Seethe** · Moment (plot card)
  - Card: "When this card is revealed, destroy all units on a non-home planet controlled by the puppeted player."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: Puppet strings lift the lost garrison and drop it into black tar.

Asset paths: `assets/data/factions/te_factions.json:131` (Firmament), `assets/data/factions/te_factions.json:198` (Obsidian); the plot cards are in `assets/data/genericcards/firmament_plots.json`.

## Hacan

- [ ] **Masters of Trade** · Ability
  - Card: "You do not have to spend a command token to resolve the secondary ability of the 'Trade' strategy card."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Guild Ships** · Ability
  - Card: "You can negotiate transactions with players who are not your neighbor."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Arbiters** · Ability
  - Card: "When you are negotiating a transaction, action cards can be exchanged as part of that transaction."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Quantum Datahub Node (`qdn`)** · Faction tech
  - Card: "At the end of the strategy phase, you may spend 1 token from your strategy pool and give another player 3 of your trade goods..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Production Biomes (`pm`)** · Faction tech
  - Card: "ACTION: Exhaust this card and spend 1 token from your strategy pool to gain 4 trade goods and choose 1 other player; that player gains 2..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Wrath of Kenara** · Flagship
  - Card: "After you roll a die during a space combat in this system, you may spend 1 trade good to apply +1 to the result."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Pride of Kenara** · Mech
  - Card: "This planet's planet card may be traded as part of a transaction..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Harrugh Gefhara** · Hero
  - Card: "When 1 or more of your units use PRODUCTION: You may reduce the cost of each of your units to 0 during this use of PRODUCTION."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Gila the Silvertongue** · Commander
  - Card: "When you cast votes: You may spend any number of trade goods; cast 2 additional votes for each trade good spent."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Carth of Golden Sands** · Agent
  - Card: "During the action phase: You may exhaust this card to gain 2 commodities or replenish another player's commodities."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Trade Convoys** · Promissory note
  - Card: "While this card is in your play area, you may negotiate transactions with players who are not your neighbor."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Auto-Factories (`hacanbt`)** · Breakthrough
  - Card: "When you produce 3 or more non-fighter ships, place 1 command token from your reinforcements into your fleet pool."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:134` (faction block).

## Jol-Nar

- [ ] **Fragile** · Ability
  - Card: "Apply -1 to the result of each of your unit's combat rolls."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Brilliant** · Ability
  - Card: "When you spend a command token to resolve the secondary ability of the 'Technology' strategy card: You may resolve the primary ability instead."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Analytical** · Ability
  - Card: "When you research a technology that is not a unit upgrade technology: You may ignore 1 prerequisite."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **E-Res Siphons (`ers`)** · Faction tech
  - Card: "After another player activates a system that contains 1 or more of your ships, gain 4 trade goods."
  - Now: ⚪ NONE — rejected: automatic and frequent
  - Decision:
  - How it should look:
- [ ] **Spatial Conduit Cylinder (`scc`)** · Faction tech
  - Card: "that system is adjacent to all other systems that contain 1 or more of your units during this activation."
  - Now: ⚪ NONE — idea: thin blue conduits light up from the activated system to every Jol-Nar system (recommended, map)
  - Decision:
  - How it should look:
- [ ] **J.N.S. Hylarim** · Flagship · battle
  - Card: "each result of 9 or 10, before applying modifiers, produces 2 additional hits."
  - Now: 🔁 REDRAW (T-0043) — planned: the dish firing a three-pronged lance, the die burning on the hull
  - Decision:
  - How it should look:
- [ ] **Shield Paling** · Mech
  - Card: "Your infantry on this planet are not affected by your Fragile faction ability."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Rin, the Master's Legacy** · Hero
  - Card: "ACTION: For each non-unit upgrade technology you own, you may replace that technology with any technology of the same color from the deck."
  - Now: 🔁 REDRAW (T-0043) — planned: a laboratory tank, technology cards swapping through the water (the printed circuit was any sci-fi faction)
  - Decision:
  - How it should look:
- [ ] **Agnlan Oln** · Commander
  - Card: "After you roll dice for a unit ability: You may reroll any of those dice."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Doctor Sucaban** · Agent
  - Card: "You may exhaust this card to allow that player to remove any number of their infantry from the game board..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Research Agreement** · Promissory note
  - Card: "After the Jol-Nar player researches a technology that is not a faction technology: Gain that technology."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Specialized Compounds (`jolnarbt`)** · Breakthrough
  - Card: "you may exhaust a planet that has a technology specialty instead of spending resources..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:203` (faction block).

## Keleres

One section for all three variants: same abilities, techs, flagship and mech; the hero, the home system
and the Rider note depend on the faction chosen at setup.

Thunder's Edge is enabled, so I.I.H.Q. Modernization is no longer a Keleres faction tech: it is the
breakthrough below, and Executive Order (`assets/data/technologies/te_techs.json:158`) takes its tech slot
(`StaticDataRegistry._apply_thunders_edge_breakthrough_techs`, `tests/test_registry.py:169`). The raw faction
block in `keleres.json` still lists `iihq`; the engine swaps it. Corrected 2026-12-05 after the user flagged it.

- [ ] **The Tribunii** · Ability
  - Card: "During setup, choose a Keleres hero that corresponds to an unused faction..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Council Patronage** · Ability
  - Card: "At the start of the strategy phase: Replenish your commodities, then gain 1 trade good."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Law's Order** · Ability
  - Card: "At the start of any player's turn: You may spend 1 trade good or 1 commodity to treat all laws as blank until the end of that turn."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Executive Order (`executiveorder`)** · Faction tech
  - Card: "ACTION: Exhaust this card and draw the top or bottom card of the agenda deck. Players immediately vote on this agenda as if you were the speaker; you can spend trade goods and resources on this agenda as if they were votes."
  - Now: ⚪ NONE
  - Decision: none — user, 2026-12-05: no animation.
  - How it should look:
- [ ] **Agency Supply Network (`asn`)** · Faction tech
  - Card: "When you resolve a unit's PRODUCTION ability, you may resolve another of your unit's PRODUCTION abilities in any system..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Artemiris** · Flagship
  - Card: "Other players must spend 2 influence to activate the system that contains this ship."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Omniopiares** · Mech
  - Card: "Other players must spend 1 influence to commit ground forces to the planet that contains this unit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Kuuasi Aun Jalatai** · Hero (Argent)
  - Card: "Place your flagship and any combination of up to 2 cruisers or destroyers from your reinforcements into the active system."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Harka Leeds** · Hero (Mentak)
  - Card: "ACTION: Reveal cards from the action card deck until you reveal 3 action cards that have component actions."
  - Now: ✅ DONE (T-0057)
  - Decision:
  - How it should look:
- [ ] **Odlynn Myrr** · Hero (Xxcha)
  - Card: "You may cast up to 6 additional votes on this agenda. Predict aloud an outcome of this agenda..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Suffi An** · Commander
  - Card: "After you perform a component action: You may perform an additional action."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Xander Alexin Victori III** · Agent
  - Card: "At any time: You may exhaust this card to allow any player to spend commodities as if they were trade goods."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Keleres Rider (`riderm`, `riderx`, `ridera`)** · Promissory note
  - Card: "You cannot vote on this agenda. Predict aloud an outcome of this agenda..."
  - Now: ⚪ NONE (three ids, one text)
  - Decision:
  - How it should look:
- [x] **I.I.H.Q. Modernization (`keleresbt`)** · Breakthrough
  - Card: "gain the Custodia Vigilia planet card and its legendary planet ability card. You are neighbors with all players that have units or control planets in or adjacent to the Mecatol Rex system."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).

Asset paths: `assets/data/factions/keleres.json:3` (Mentak variant); the Xxcha and Argent variants are the same block at `:65` and `:127`.

## L1Z1X

- [ ] **Assimilate** · Ability
  - Card: "When you gain control of a planet: Replace each PDS and space dock that is on that planet with a matching unit from your reinforcements."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Harrow** · Ability · battle
  - Card: "At the end of each round of ground combat: Your ships in the active system may use their BOMBARDMENT abilities against your opponent's ground forces."
  - Now: ➕ READY (T-0064) — idea: red Mindnet targeting lines from orbit onto the defender's ground forces (recommended, battle)
  - Decision:
  - How it should look:
- [ ] **Inheritance Systems (`is`)** · Faction tech
  - Card: "You may exhaust this card and spend 2 resources when you research a technology; ignore all of that technology's prerequisites."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Super Dreadnought II (`sdn2`)** · Faction tech
  - Card: Unit upgrade — "Cost 4, Combat 4, Move 2, Capacity 2, SUSTAIN DAMAGE, BOMBARDMENT 4..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Super Dreadnought I and II.
- [ ] **[0.0.1]** · Flagship
  - Card: "hits produced by this ship and by your dreadnoughts in this system must be assigned to non-fighter ships if able."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Annihilator** · Mech
  - Card: "While not participating in ground combat, this unit can use its BOMBARDMENT ability on planets in its system as if it were a ship."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Helmsman** · Hero
  - Card: "ACTION: Choose 1 system that does not contain other players' ships; you may move your flagship and any number of your dreadnoughts..."
  - Now: ✅ DONE (T-0057)
  - Decision:
  - How it should look:
- [ ] **2RAM** · Commander
  - Card: "At any time: Units that have PLANETARY SHIELD do not prevent you from using BOMBARDMENT."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **I48S** · Agent
  - Card: "After a player activates a system: You may exhaust this card to allow that player to replace 1 of their infantry in the active system with 1 mech..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Cybernetic Enhancements** · Promissory note
  - Card: "When you gain command tokens during the status phase: Gain 1 additional command token."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Fealty Uplink (`l1z1xbt`)** · Breakthrough
  - Card: "When you gain control of a planet, place infantry from your reinforcements equal to that planet's influence value on that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:274` (faction block).

## Letnev

- [ ] **Munitions Reserves** · Ability · battle
  - Card: "At the start of each round of space combat: You may spend 2 trade goods to re-roll any number of your dice during that combat round."
  - Now: 🔁 REDRAW (T-0043) — planned: two spent trade goods turning into two shells (the shell casings were a generic military icon)
  - Decision:
  - How it should look:
- [ ] **Armada** · Ability
  - Card: "The maximum number of non-fighter ships you can have in each system is equal to 2 more than the number of tokens in your fleet pool."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **L4 Disruptors (`l4`)** · Faction tech
  - Card: "During an invasion, units cannot use SPACE CANNON against your units."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Non-Euclidean Shielding (`nes`)** · Faction tech
  - Card: "When 1 of your units uses SUSTAIN DAMAGE, cancel 2 hits instead of 1."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Arc Secundus** · Flagship
  - Card: "Other players' units in this system lose PLANETARY SHIELD. At the start of each space combat round, repair this ship."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dunlain Reaper** · Mech · battle
  - Card: "DEPLOY: At the start of a round of ground combat, you may spend 2 resources to replace 1 of your infantry in that combat with 1 mech."
  - Now: ⚪ NONE — idea: armour plates close over one infantry and it stands up as the mech (optional, battle)
  - Decision:
  - How it should look:
- [ ] **Darktalon Treilla** · Hero
  - Card: "the number of non-fighter ships you can have in systems is not limited by laws or by the number of command tokens in your fleet pool during this game round."
  - Now: 🔁 REDRAW (T-0043) — planned: rank after rank of ship shadows filling the system (the reticle was a stock lock-on; the shadows stay)
  - Decision:
  - How it should look:
- [ ] **Rear Admiral Farran** · Commander
  - Card: "After 1 of your units uses SUSTAIN DAMAGE: You may gain 1 trade good."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Viscount Unlenn** · Agent
  - Card: "At the start of a space combat round: You may exhaust this card to choose 1 ship in the active system; that ship rolls 1 additional die..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **War Funding** · Promissory note · battle
  - Card: "After you and your opponent roll dice during space combat: You may reroll all of your opponent's dice. You may reroll any number of your dice."
  - Now: ⚪ NONE — idea: the rival's dice are swept back up and fall again (recommended, battle)
  - Decision:
  - How it should look:
- [x] **Gravleash Maneuvers (`letnevbt`)** · Breakthrough
  - Card: "apply +X to the results of 1 of your ship's rolls, where X is the number of ship types you have in the combat..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).

Asset paths: `assets/data/factions/base.json:341` (faction block).

## Mahact

- [ ] **Edict** · Ability · battle
  - Card: "When you win a combat: Place 1 command token from your opponent's reinforcements in your fleet pool..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Imperia** · Ability
  - Card: "While another player's command token is in your fleet pool, you can use the ability of that player's commander, if it is unlocked."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Hubris** · Ability
  - Card: "During setup, purge your 'Alliance' promissory note..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Crimson Legionnaire II (`cl2`)** · Faction tech
  - Card: "After this unit is destroyed, gain 1 commodity or convert 1 of your commodities to a trade good..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Crimson Legionnaire I and II.
- [ ] **Genetic Recombination (`gr`)** · Faction tech
  - Card: "that player must cast at least 1 vote for an outcome of your choice or remove 1 token from their fleet pool..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Arvicon Rex** · Flagship
  - Card: "During combat against an opponent whose command token is not in your fleet pool, apply +2 to the results of this unit's combat rolls."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Starlancer** · Mech
  - Card: "After a player whose command token is in your fleet pool activates this system, you may spend their token from your fleet pool to end their turn..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Airo Shir Aur** · Hero
  - Card: "ACTION: Move all units in the space area of any system to an adjacent system that contains a different player's ships..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [x] **Il Na Viroset** · Commander
  - Card: "During your tactical actions: you can activate systems that contain your command tokens..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Jae Mir Kan** · Agent
  - Card: "When you would spend a command token during the secondary ability of a strategic action: You may exhaust this card..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Scepter of Dominion** · Promissory note
  - Card: "each other player who has a token on the Mahact player's command sheet places a token from their reinforcements in that system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Vaults of the Heir (`mahactbt`)** · Breakthrough
  - Card: "ACTION: Exhaust this card and purge 1 of your technologies to gain 1 relic."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/pok.json:111` (faction block).

## Mentak

- [ ] **Ambush** · Ability · battle
  - Card: "At the start of a space combat: You may roll 1 die for each of up to 2 of your cruisers or destroyers in the system."
  - Now: ✅ DONE (T-0057)
  - Decision:
  - How it should look:
- [ ] **Pillage** · Ability
  - Card: "After 1 of your neighbors gains trade goods or resolves a transaction: If they have 3 or more trade goods, you may take 1 of their trade goods..."
  - Now: ➕ READY (T-0064) — idea: a grappling line from the Mentak fleet snatches coins out of the neighbour's flow (recommended, map)
  - Decision:
  - How it should look:
- [ ] **Mirror Computing (`mc`)** · Faction tech
  - Card: "When you spend trade goods, each trade good is worth 2 resources or influence instead of 1."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Salvage Operations (`so`)** · Faction tech
  - Card: "After you win or lose a space combat, gain 1 trade good; if you won the combat, you may also produce 1 ship..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Fourth Moon** · Flagship
  - Card: "Other players' ships in this system cannot use SUSTAIN DAMAGE."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Moll Terminus** · Mech
  - Card: "Other players' ground forces on this planet cannot use SUSTAIN DAMAGE."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ipswitch, Loose Cannon** · Hero
  - Card: "for each other player's ship that is destroyed during this combat, place 1 ship of that type from your reinforcements in the active system."
  - Now: 🔁 REDRAW (T-0043) — planned: a wreck's plates pulled across on chains, re-welded in Mentak orange — needs a battle version (it fires at combat start. Hooks were genre pirates)
  - Decision:
  - How it should look:
- [ ] **S'ula Mentarion** · Commander
  - Card: "After you win a space combat: You may force your opponent to give you 1 promissory note from their hand."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Suffi An** · Agent
  - Card: "After the Pillage faction ability is used against another player: You may exhaust this card..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Promise of Protection** · Promissory note
  - Card: "the Mentak player cannot use their Pillage faction ability against you."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **The Table's Grace (`mentakbt`)** · Breakthrough
  - Card: "If you have the Cruiser II unit upgrade technology, flip this card and place it on top of Cruiser II."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: New look and battle effect for the Cruiser II that carries this flipped card, in the spirit of rule U1.

Asset paths: `assets/data/factions/base.json:407` (faction block).

## Muaat

- [ ] **Star Forge** · Ability
  - Card: "ACTION: Spend 1 token from your strategy pool to place either 2 fighters or 1 destroyer ... in a system that contains 1 or more of your war suns."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Gashlai Physiology** · Ability
  - Card: "Your ships can move through supernovas."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Prototype War Sun II (`pws2`)** · Faction tech
  - Card: Unit upgrade — "Cost 10, Combat 3(x3), Move 3, Capacity 6, SUSTAIN DAMAGE, BOMBARDMENT 3(x3)..."
  - Now: ⚪ NONE (Muaat's own war sun is Prototype War Sun I, `muaat_warsun`, `assets/data/units/pok.json:594`)
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Prototype War Sun I and II.
- [ ] **Magmus Reactor (`mr`)** · Faction tech
  - Card: "Each supernova that contains 1 or more of your units gains the PRODUCTION 5 ability as if it were 1 of your units."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Inferno** · Flagship
  - Card: "ACTION: Spend 1 token from your strategy pool to place 1 cruiser in this unit's system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ember Colossus** · Mech
  - Card: "When you use your Star Forge faction ability in this system or an adjacent system, you may place 1 infantry ... with this unit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Adjudicator Ba'al** · Hero
  - Card: "You may destroy all other players' units in that system and replace that system tile with the Muaat supernova tile."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Magmus** · Commander
  - Card: "After you spend a token from your strategy pool: You may gain 1 trade good."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Umbat** · Agent
  - Card: "that player may produce up to 2 units that each have a cost of 4 or less in a system that contains one of their war suns or their flagship."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Fires of the Gashlai** · Promissory note
  - Card: "gain your war sun unit upgrade technology card."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Stellar Genesis (`muaatbt`)** · Breakthrough
  - Card: "place the Avernus planet token into a non-home system that is adjacent to a planet you control; gain control and ready it."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).

Asset paths: `assets/data/factions/base.json:475` (faction block).

## Naalu

- [x] **Telepathic** · Ability
  - Card: "At the end of the strategy phase: Place the Naalu '0' token on your strategy card; you are first in initiative order."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Foresight** · Ability
  - Card: "You may place 1 token from your strategy pool in an adjacent system ... move your ships from the active system into that system."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Neuroglaive (`ng`)** · Faction tech
  - Card: "that player removes 1 token from their fleet pool and returns it to their reinforcements."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Hybrid Crystal Fighter II (`hcf2`)** · Faction tech
  - Card: Unit upgrade — "Cost 1(x2), Combat 7, Move 2. This unit may move without being transported..."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Hybrid Crystal Fighter I and II.
- [ ] **Matriarch** · Flagship
  - Card: "During an invasion in this system, you may commit fighters to planets as if they were ground forces."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Iconoclast TE** · Mech
  - Card: "DEPLOY: When another player gains a relic, place 1 mech on any planet you control."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Oracle** · Hero
  - Card: "At the end of the status phase: You may force each other player to give you 1 promissory note from their hand."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **M'aban** · Commander
  - Card: "You may look at your neighbors' hands of promissory notes and the top and bottom card of the agenda deck."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Z'eu** · Agent
  - Card: "After any player's command token is placed in a system: You may exhaust this card to return that token to that player's reinforcements."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Gift of Prescience** · Promissory note
  - Card: "place the Naalu '0' token on your strategy card; you are the first in initiative order."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Mindsieve (`naalubt`)** · Breakthrough
  - Card: "you may give them a promissory note to resolve it without spending a command token."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:540` (faction block).

## Naaz-Rokha

- [ ] **Distant Suns** · Ability
  - Card: "When you explore a planet that contains 1 of your mechs: You may draw 1 additional card; choose 1 to resolve and discard the rest."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Fabrication** · Ability
  - Card: "ACTION: Either purge 2 of your relic fragments of the same type to gain 1 relic or purge 1 of your relic fragments to gain 1 command token."
  - Now: ⚪ NONE — rejected: an ACTION with nothing on the board
  - Decision:
  - How it should look:
- [ ] **Pre-Fab Arcologies (`pfa`)** · Faction tech
  - Card: "After you explore a planet, ready that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Supercharge (`sc`)** · Faction tech
  - Card: "At the start of a combat round, you may exhaust this card to apply +1 to the result of each of your unit's combat rolls..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Visz El Vir** · Flagship
  - Card: "Your mechs in this system roll 1 additional die during combat."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Eidolon / Z-Grav Eidolon** · Mech · battle
  - Card: "If this unit is in the space area of the active system at the start of a space combat, flip this card."
  - Now: ✅ DONE (T-0057)
  - Decision:
  - How it should look:
- [ ] **Hesh and Prit** · Hero
  - Card: "ACTION: Gain 1 relic and perform the secondary ability of up to 2 readied or unchosen strategy cards..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Dart and Tai** · Commander
  - Card: "After you gain control of a planet that was controlled by another player: You may explore that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Garv and Gunn** · Agent
  - Card: "At the end of a player's turn: You may exhaust this card to allow that player to explore 1 of their planets."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Black Market Forgery** · Promissory note
  - Card: "ACTION: Purge 2 of your relic fragments of the same type to gain 1 relic."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Absolute Synergy (`naazbt`)** · Breakthrough
  - Card: "When you have 4 mechs in the same system, you may return 3 of those mechs to your reinforcements to flip this card..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).

Asset paths: `assets/data/factions/pok.json:189` (faction block).

## Nekro

- [ ] **Galactic Threat** · Ability
  - Card: "You cannot vote on agendas. Once per agenda phase, after an agenda is revealed: You may predict aloud the outcome of that agenda..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Technological Singularity** · Ability · battle
  - Card: "Once per combat, after 1 of your opponent's units is destroyed: You may gain 1 technology that is owned by that player."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Propagation** · Ability
  - Card: "You cannot research technology. When you would research a technology: Gain 3 command tokens instead."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Valefar Assimilator X (`vax`)** · Faction tech
  - Card: "you may place the 'X' assimilator token on a faction technology owned by that player instead..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Valefar Assimilator Y (`vay`)** · Faction tech
  - Card: Same text with the "Y" token.
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Alastor** · Flagship
  - Card: "At the start of a space combat, choose any number of your ground forces in this system to participate in that combat as if they were ships."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Mordred** · Mech
  - Card: "During combat against an opponent who has an 'X' or 'Y' token on 1 or more of their technologies, apply +2..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **UNIT.DSGN.FLAYESH** · Hero
  - Card: "ACTION: Choose a planet that has a technology specialty ... Destroy any other player's units on that planet. Gain trade goods ... and gain 1 technology..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Nekro Acidos** · Commander
  - Card: "After you gain a technology: You may draw 1 action card."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Nekro Malleon** · Agent
  - Card: "that player may discard 1 action card or spend 1 command token from their command sheet to gain 2 trade goods."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Antivirus** · Promissory note
  - Card: "the Nekro player cannot use their Technological Singularity faction ability against you."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Valefar Assimilator Z (`nekrobt`)** · Breakthrough
  - Card: "you may instead place one of your 'Z' assimilator tokens on that player's faction sheet..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:607` (faction block).

## Nomad

- [ ] **The Company** · Ability
  - Card: "During setup, take the 2 additional Nomad faction agents and place them next to your faction sheet; you have 3 agents."
  - Now: ⚪ NONE (all three agents are listed below)
  - Decision:
  - How it should look:
- [ ] **Future Sight** · Ability
  - Card: "During the Agenda phase, after an outcome that you voted for or predicted is resolved: Gain 1 trade good."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Memoria II (`m2`)** · Faction tech
  - Card: "You may treat this unit as if it were adjacent to systems that contain one or more of your mechs."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Temporal Command Suite (`tcs`)** · Faction tech
  - Card: "After any player's agent becomes exhausted, you may exhaust this card to ready that agent..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Memoria I** · Flagship
  - Card: "You may treat this unit as if it were adjacent to systems that contain 1 or more of your mechs."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Quantum Manipulator** · Mech
  - Card: "While this unit is in a space area during combat, you may use its SUSTAIN DAMAGE ability to cancel a hit..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ahk-Syl Siven** · Hero
  - Card: "your flagship and units it transports can move out of systems that contain your command tokens during this game round."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **The Thundarian** · Agent · battle
  - Card: "hits are not assigned to either player's units. Return to the start of this combat round's 'Roll Dice' step."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Artuno the Betrayer** · Agent
  - Card: "You may exhaust this card to place an equal number of trade goods on this card..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Field Marshal Mercer** · Agent
  - Card: "You may exhaust this card to allow that player to remove up to 2 of their ground forces ... and place them on planets they control..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Navarch Feng** · Commander
  - Card: "When you produce: You can produce your flagship without spending resources."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Cavalry** · Promissory note
  - Card: "treat 1 of your non-fighter ships as if it has the SUSTAIN DAMAGE ability, combat value, and ANTI-FIGHTER BARRAGE value of the Nomad's flagship."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Thunder's Paradox (`nomadbt`)** · Breakthrough
  - Card: "At the start of any player's turn, you may exhaust 1 of your agents to ready any other agent."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/pok.json:147` (faction block).

## Ral Nel

- [ ] **Survival Instinct** · Ability
  - Card: "You may move up to 2 of your ships into the active system from adjacent systems that do not contain your command tokens."
  - Now: 🟢 KEEP (T-0043) (plays as the `survival` moment)
  - Decision:
  - How it should look:
- [ ] **Miniaturization** · Ability
  - Card: "You may place your structures that are in space areas onto planets you control in their respective systems."
  - Now: ❌ REMOVED (T-0065) (the printer scan was a pun on the word)
  - Decision:
  - How it should look:
- [x] **Nanomachines (`nanomachines`)** · Faction tech
  - Card: "ACTION: Exhaust this card to place 1 PDS on a planet you control..."
  - Now: ✅ DONE (T-0949)
  - Decision: keep (restored 2026-12-25)
  - How it should look: Metal dust builds a PDS, mends units or exchanges face-down cards according to the choice.
- [x] **Linkship II (`linkship2`)** · Faction tech
  - Card: "This unit can use the SPACE CANNON ability of one of your structures in its space area..."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Linkship I and II.
- [ ] **Last Dispatch** · Flagship
  - Card: "When this unit retreats, you may destroy 1 ship in the active system that does not have SUSTAIN DAMAGE."
  - Now: 🟢 KEEP (T-0043) (plays as the `dispatch` moment)
  - Decision:
  - How it should look:
- [ ] **Alarum** · Mech
  - Card: "At the end of a round of combat on this planet, you may move up to 2 of your ground forces to this planet from planets in adjacent systems."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Director Nel** · Hero
  - Card: "You may choose to no longer be passed; if you do, gain 2 command tokens, draw 1 action card, and purge this card."
  - Now: 🔁 REDRAW (T-0043) — planned: the pass marker burning out in carrier noise (the padlock was a pun on the pass token)
  - Decision:
  - How it should look:
- [ ] **Watchful Ojz** · Commander
  - Card: "Immediately retreat up to 2 of your ships from the active system to an adjacent system..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Kan Kip Rel** · Agent
  - Card: "ACTION: Exhaust this card to draw 2 action cards; give 1 of those cards to another player."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Nano-Link Permit** · Promissory note
  - Card: "You may move your structures from adjacent systems that do not contain your command tokens onto planets you control in the active system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Data Skimmer (`ralnelbt`)** · Breakthrough
  - Card: "when other players would discard action cards, they are placed on this card instead."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/te_factions.json:308` (faction block).

## Saar

- [ ] **Scavenge** · Ability
  - Card: "After you gain control of a planet: Gain 1 trade good."
  - Now: ⚪ NONE — rejected: automatic and frequent
  - Decision:
  - How it should look:
- [ ] **Nomadic** · Ability
  - Card: "You can score objectives even if you do not control the planets in your home system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Floating Factory II (`ffac2`)** · Faction tech
  - Card: "This unit is placed in a space area instead of on a planet. This unit can move and retreat as if it were a ship..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Floating Factory I and II.
- [ ] **Chaos Mapping (`cm`)** · Faction tech
  - Card: "Other players cannot activate asteroid fields that contain 1 or more of your ships."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Son of Ragh** · Flagship
  - Card: No printed ability (`units/pok.json:925`).
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Scavenger Zeta** · Mech
  - Card: "DEPLOY: After you gain control of a planet, you may spend 1 trade good to place 1 mech on that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Gurno Aggero** · Hero
  - Card: "ACTION: Choose 1 system that is adjacent to 1 of your space docks. Destroy all other players' infantry and fighters in that system."
  - Now: 🔁 REDRAW (T-0043) — planned: the dock relay firing, a ring of vitrified rock spreading (the abstract blast ring had nothing of the Saar in it)
  - Decision:
  - How it should look:
- [ ] **Rowl Sarrig** · Commander
  - Card: "When you produce fighters or infantry: You may place each of those units at any of your space docks that are not blockaded."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Captain Mendosa** · Agent
  - Card: "You may exhaust this card to increase the move value of 1 of that player's ships..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ragh's Call** · Promissory note
  - Card: "Remove all of the Saar player's ground forces from that planet and place them on a planet controlled by the Saar player."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Deorbit Barrage (`saarbt`)** · Breakthrough
  - Card: "ACTION: Exhaust this card and spend any amount of resources to choose a planet up to 2 systems away from an asteroid field that contains your ships..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:672` (faction block).

## Sardakk

- [ ] **Unrelenting** · Ability
  - Card: "Apply +1 to the result of each of your unit's combat rolls."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Exotrireme II (`exo2`)** · Faction tech · battle
  - Card: "After a round of space combat, you may destroy this unit to destroy up to 2 ships in this system."
  - Now: 🟢 KEEP (T-0043)
  - Decision: new
  - How it should look: Keep the live sacrifice animation unchanged; add the unit look and battle effect of rule U1 (Exotrireme I and II).
- [ ] **Valkyrie Particle Weave (`vpw`)** · Faction tech
  - Card: "if your opponent produced 1 or more hits, you produce 1 additional hit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **C'morran N'orr** · Flagship
  - Card: "Apply +1 to the result of each of your other ship's combat rolls in this system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Valkyrie Exoskeleton** · Mech
  - Card: "After this unit uses its SUSTAIN DAMAGE ability during ground combat, it produces 1 hit against your opponent's ground forces..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Sh'val, Harbinger** · Hero
  - Card: "You may skip directly to the 'Commit Ground Forces' step..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **G'hom Sek'kus** · Commander
  - Card: "You can commit (move) up to 1 ground force from each planet in the active system and each planet in adjacent systems..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **T'ro** · Agent
  - Card: "that player may place 2 infantry from their reinforcements on a planet they control in the active system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Tekklar Legion** · Promissory note
  - Card: "Apply +1 to the result of each of your unit's combat rolls during this combat..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **N'orr Supremacy (`sardakkbt`)** · Breakthrough
  - Card: "After you win a combat, either gain 1 command token or research a unit upgrade technology."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:737` (faction block).

## Sol

- [ ] **Orbital Drop** · Ability
  - Card: "ACTION: Spend 1 token from your strategy pool to place 2 infantry from your reinforcements on 1 planet you control."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Versatile** · Ability
  - Card: "When you gain command tokens during the status phase: Gain 1 additional command token."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Spec Ops II (`so2`)** · Faction tech
  - Card: "After this unit is destroyed, roll 1 die. If the result is 5 or greater, place the unit on this card..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Spec Ops I and II.
- [x] **Advanced Carrier II (`ac2`)** · Faction tech
  - Card: Unit upgrade — "Cost 3, Combat 9, Move 2, Capacity 8, SUSTAIN DAMAGE."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Advanced Carrier I and II.
- [ ] **Genesis** · Flagship
  - Card: "At the end of the status phase, place 1 infantry from your reinforcements in this system's space area."
  - Now: ⚪ NONE — rejected: automatic and frequent (once per round)
  - Decision:
  - How it should look:
- [ ] **ZS Thunderbolt M2** · Mech
  - Card: "DEPLOY: After you use your Orbital Drop faction ability, you may spend 3 resources to place 1 mech on that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Jace X, 4th Air Legion** · Hero
  - Card: "ACTION: Remove each of your command tokens from the game board and return them to your reinforcements."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Claire Gibson** · Commander
  - Card: "At the start of a ground combat on a planet you control: You may place 1 infantry from your reinforcements on that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Evelyn DeLouis** · Agent
  - Card: "choose 1 ground force in the active system; that ground force rolls 1 additional die during this combat round."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Military Support** · Promissory note
  - Card: "you may place 2 infantry from your reinforcements on any planet you control."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Bellum Gloriosum (`solbt`)** · Breakthrough
  - Card: "you may also produce any combination of ground forces or fighters up to that ship's capacity..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:801` (faction block).

## Titans

- [ ] **Terragenesis** · Ability
  - Card: "After you explore a planet that does not have a sleeper token: You may place or move 1 sleeper token onto that planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Awaken** · Ability
  - Card: "After you activate a system that contains 1 or more of your sleeper tokens: You may replace each of those tokens with 1 PDS..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Coalescence** · Ability
  - Card: "your units must participate in combat during the 'Space Combat' or 'Ground Combat' steps."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Hel-Titan II (`ht2`)** · Faction tech
  - Card: "This unit is treated as both a structure and a ground force. It cannot be transported."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Hel-Titan I and II.
- [x] **Saturn Engine II (`se2`)** · Faction tech
  - Card: Unit upgrade — "Cost 2, Combat 6, Move 3, Capacity 2, SUSTAIN DAMAGE."
  - Now: ⚪ NONE
  - Decision: new (user 2026-12-06: every faction unit stands out)
  - How it should look: Faction unit rule U1 (see "Shared rules from the user's answers"). Covers Saturn Engine I and II.
- [ ] **Ouranos** · Flagship
  - Card: "DEPLOY: After you activate a system that contains 1 or more of your PDS, you may replace 1 of those PDS with this unit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Hecatoncheires** · Mech
  - Card: "DEPLOY: When you would place a PDS on a planet, you may place 1 mech and 1 infantry on that planet instead."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ul the Progenitor** · Hero
  - Card: "ACTION: Ready Elysium and attach this card to it. Its resource and influence values are each increased by 3..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Tungstantus** · Commander
  - Card: "When 1 or more of your units use PRODUCTION: You may gain 1 trade good."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Tellurian** · Agent
  - Card: "Before a hit would be assigned: You may exhaust this card to cancel that hit."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Terraform** · Promissory note
  - Card: "Attach this card to a non-home planet you control other than Mecatol Rex..."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Slumberstate Computing (`titansbt`)** · Breakthrough
  - Card: "you may choose for your units to coexist instead..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/pok.json:227` (faction block).

## Winnu

- [x] **Blood Ties** · Ability
  - Card: "You do not have to spend influence to remove the custodians token from Mecatol Rex."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Reclamation** · Ability
  - Card: "You may place 1 PDS and 1 space dock from your reinforcements on Mecatol Rex."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [x] **Lazax Gate Folding (`lgf`)** · Faction tech
  - Card: "treat its system as if it has both an alpha and beta wormhole."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Show an alpha and a beta wormhole mark on the system and draw its connections with the existing wormhole connection helper (`WormholeLinkLayer`).
- [ ] **Hegemonic Trade Policy (`htp`)** · Faction tech
  - Card: "swap the resource and influence values of 1 planet you control during that use of Production."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Salai Sai Corian** · Flagship
  - Card: "it rolls a number of dice (hit on a 7) equal to the number of your opponent's non-fighter ships in this system."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Reclaimer** · Mech
  - Card: "you may place 1 PDS or 1 space dock from your reinforcements on this planet."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Mathis Mathinus** · Hero
  - Card: "ACTION: Perform the primary ability of any strategy card..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **Rickar Rickani** · Commander
  - Card: "Apply +2 to the result of each of your unit's combat rolls in the Mecatol Rex system, your home system..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Berekar Berekon** · Agent
  - Card: "You may exhaust this card to reduce the combined cost of the produced units by 2."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Acquiescence** · Promissory note
  - Card: "You do not have to spend or place a command token to resolve the secondary ability of that strategy card."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Imperator (`winnubt`)** · Breakthrough
  - Card: "Apply +1 to the results of each of your unit's combat rolls for each 'Support for the Throne' in your opponent's play area."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:866` (faction block).

## Xxcha

- [ ] **Peace Accords** · Ability
  - Card: "You may gain control of 1 planet other than Mecatol Rex that does not contain any units and is in a system that is adjacent to a planet you control."
  - Now: 🔁 REDRAW (T-0043) — planned: garden fronds and a shell seal closing over the new planet (the olive branch was Earth's peace emblem)
  - Decision:
  - How it should look:
- [ ] **Quash** · Ability
  - Card: "When an agenda is revealed: You may spend 1 token from your strategy pool to discard that agenda and reveal 1 agenda from the top of the deck."
  - Now: ➕ READY (T-0064) — not recommended: the agenda window only, needs a new surface there; the weakest of the six
  - Decision:
  - How it should look:
- [ ] **Instinct Training (`it`)** · Faction tech
  - Card: "when another player plays an action card; cancel that action card."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Nullification Field (`nf`)** · Faction tech
  - Card: "immediately end that player's turn."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Loncara Ssodu** · Flagship
  - Card: "You may use this unit's SPACE CANNON against ships that are in adjacent systems."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Indomitus** · Mech
  - Card: "You may use this unit's SPACE CANNON against ships that are in adjacent systems."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Xxekir Grom** · Hero
  - Card: "When you exhaust planets: combine the values of their resources and influence."
  - Now: 🔁 REDRAW (T-0043) — planned: the dome as a Xxcha shell with growth rings (the force dome was a generic shield)
  - Decision:
  - How it should look:
- [ ] **Elder Qanoj** · Commander
  - Card: "Each planet you exhaust to cast votes provides 1 additional vote."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ggrocuto Rinn** · Agent
  - Card: "ACTION: Exhaust this card to ready any planet..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Political Favor** · Promissory note
  - Card: "discard the revealed agenda and reveal 1 agenda from the top of the deck."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Archon's Gift (`xxchabt`)** · Breakthrough
  - Card: "You can spend influence as if it were resources. You can spend resources as if it were influence."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:938` (faction block).

## Yin

- [ ] **Indoctrination** · Ability · battle
  - Card: "You may spend 2 influence to replace 1 of your opponent's participating infantry with 1 infantry from your reinforcements."
  - Now: ✅ DONE (T-0063)
  - Decision:
  - How it should look:
- [x] **Devotion** · Ability · battle
  - Card: "You may destroy 1 of your cruisers or destroyers in the active system to produce 1 hit and assign it to 1 of your opponent's ships..."
  - Now: ➕ READY (T-0064) — idea: the Yin ship flares violet and collapses, one beam to the enemy (recommended, battle; quiet, the T-0063 measure)
  - Decision: new
  - How it should look: The Yin ship flies straight into the enemy ship and hits it. Replaces the idea in `Now`.
- [ ] **Yin Spinner (`yso`)** · Faction tech
  - Card: "place up to 2 infantry from your reinforcements on any planet you control or in any space area..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Impulse Core (`ic`)** · Faction tech
  - Card: "you may destroy 1 of your cruisers or destroyers in the active system to produce 1 hit against your opponent's ships..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Van Hauge** · Flagship · battle
  - Card: "When this ship is destroyed, destroy all ships in this system."
  - Now: ➕ READY (T-0064) — idea: a violet implosion, the destroyed ships dissolve (battle; optional, the same ship-death beat as Devotion)
  - Decision:
  - How it should look:
- [ ] **Moyin's Ashes** · Mech
  - Card: "DEPLOY: When you use your Indoctrination faction ability, you may spend 1 additional influence to replace your opponent's unit with 1 mech..."
  - Now: ⚪ NONE (Indoctrination's animation already covers the egg opening on the mech)
  - Decision:
  - How it should look:
- [ ] **Dannel of the Tenth** · Hero
  - Card: "ACTION: Commit up to 3 infantry from your reinforcements to any non-home planets..."
  - Now: ✅ DONE (T-0063)
  - Decision:
  - How it should look:
- [ ] **Brother Omar** · Commander
  - Card: "This card satisfies a green technology prerequisite..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Brother Milor** · Agent
  - Card: "You may exhaust this card to allow that player to place 2 fighters in the destroyed unit's system..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Greyfire Mutagen** · Promissory note
  - Card: "Replace 1 of your opponent's infantry with 1 infantry from your reinforcements."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Yin Ascendant (`yinbt`)** · Breakthrough
  - Card: "gain the alliance ability of a random, unused faction."
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: Show which alliance ability was received (the faction it came from).

Asset paths: `assets/data/factions/base.json:1004` (faction block).

## Yssaril

- [ ] **Stall Tactics** · Ability
  - Card: "ACTION: Discard 1 action card from your hand."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Scheming** · Ability
  - Card: "When you draw 1 or more action cards: Draw 1 additional action card. Then, choose and discard 1 action card from your hand."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Crafty** · Ability
  - Card: "You can have any number of action cards in your hand..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Transparasteel Plating (`tp`)** · Faction tech
  - Card: "During your turn of the action phase, players that have passed cannot play action cards."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Mageon Implants (`mi`)** · Faction tech
  - Card: "ACTION: Exhaust this card to look at another player's hand of action cards. Choose 1 of those cards and add it to your hand."
  - Now: 🔁 REDRAW (T-0043) — planned: cards sliding out of the rival's shadow, one peeling away (the shadow claw was a generic thief)
  - Decision:
  - How it should look:
- [ ] **Y'sia Y'ssrila** · Flagship
  - Card: "This ship can move through systems that contain other player's ships."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Blackshade Infiltrator** · Mech
  - Card: "DEPLOY: After you use your Stall Tactics faction ability, you may place 1 mech on a planet you control."
  - Now: ⚪ NONE — idea: the mech rises out of jungle shadow on the planet (recommended, map)
  - Decision:
  - How it should look:
- [ ] **Kyver, Blade and Key** · Hero
  - Card: "Each other player shows you 1 action card from their hand..."
  - Now: 🟢 KEEP (T-0043)
  - Decision:
  - How it should look:
- [ ] **So Ata** · Commander
  - Card: "You may look at that player's action cards, promissory notes, or secret objectives."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Ssruu** · Agent
  - Card: "This card has the text ability of each other player's agent, even if that agent is exhausted."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Spy Net** · Promissory note
  - Card: "Look at the Yssaril player's hand of action cards. Choose 1 of those cards and add it to your hand."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Deepgloom Executable (`yssarilbt`)** · Breakthrough
  - Card: "You can allow other players to use your STALL TACTICS or SCHEMING faction abilities..."
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/factions/base.json:1067` (faction block).

## Relics

Not a faction: any of these can be drawn by any player. 24 relics carry an enabled source, one per
id — no relic appears in two enabled sources, so there is no winner to pick (priority
`thunders_edge pok codex4 codex3 codex2 codex1 base`, `src/core/sources.py`). Only
Stellar Converter has a recipe (`RELIC_BOARD_FX`).

- [ ] **Book of Latvinia** · Relic
  - Card: "When you gain this card, research up to 2 technologies that have no prerequisites. ACTION: Purge this card; if ..." (source `codex4`, `assets/data/relics/codexiv.json:20`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Circlet of the Void** · Relic
  - Card: "Your units do not roll for gravity rifts, and you ignore the movement effects of other anomalies. ACTION: Exhaust this ..." (source `codex4`, `assets/data/relics/codexiv.json:11`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dominus Orb** · Relic
  - Card: "Before you move units during a tactical action, you may purge this card to move and transport units that are ..." (source `pok`, `assets/data/relics/pok.json:3`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Dynamis Core** · Relic
  - Card: "While this card is in your play area, your commodity value is increased by 2. ACTION: Gain trade goods equal ..." (source `codex2`, `assets/data/relics/codexii.json:3`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Enigmatic Device** · Relic
  - Card: "Place this card faceup in your play area. ACTION: You may spend 6 resources and purge this card to research ..." (source `pok`, `assets/data/relics/fake_relics.json:3`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Heart of Ixth** · Relic
  - Card: "After any die is rolled, you may exhaust this card to add or subtract 1 from its result." (source `thunders_edge`, `assets/data/relics/te_relics.json:3`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **JR-XS455-O** · Relic
  - Card: "ACTION: Exhaust this agent and choose a player; that player may spend 3 resources to place a structure on a ..." (source `codex2`, `assets/data/relics/codexii.json:11`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Lightrail Ordnance** · Relic
  - Card: "Your space docks gain SPACE CANNON 5 (x2). You may use your space dock's SPACE CANNON against ships that are ..." (source `thunders_edge`, `assets/data/relics/te_relics.json:11`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Maw of Worlds** · Relic
  - Card: "At the start of the agenda phase, you may purge this card and exhaust all of your planets to gain ..." (source `pok`, `assets/data/relics/pok.json:11`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Metali Void Armaments** · Relic
  - Card: "During the 'Anti-Fighter Barrage' step of space combat, you may resolve ANTI-FIGHTER BARRAGE 6 (x3) against your opponent's units." (source `thunders_edge`, `assets/data/relics/te_relics.json:19`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Metali Void Shielding** · Relic
  - Card: "Each time hits are produced against 1 or more of your non-fighter ships, 1 of those ships may use SUSTAIN ..." (source `thunders_edge`, `assets/data/relics/te_relics.json:28`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Nano-Forge** · Relic
  - Card: "ACTION: Attach this card to a non-legendary, non-home planet you control; its resource and influence values are increased by 2 ..." (source `codex2`, `assets/data/relics/codexii.json:19`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Neuraloop** · Relic
  - Card: "When a public objective is revealed, you may purge one of your relics to discard that objective and replace it ..." (source `codex4`, `assets/data/relics/codexiv.json:3`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **Scepter of Emelpar** · Relic
  - Card: "When you would spend a token from your strategy pool, you may exhaust this card to spend a token from ..." (source `pok`, `assets/data/relics/pok.json:19`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **Shard of the Throne** · Relic
  - Card: "When you gain this card, gain 1 victory point; when you lose this card, lose 1 victory point. When a ..." (source `pok`, `assets/data/relics/pok.json:27`)
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **Stellar Converter** · Relic
  - Card: "ACTION: Choose 1 non-home, non-legendary planet other than Mecatol Rex in a system that is adjacent to 1 or more ..." (source `pok`, `assets/data/relics/pok.json:35`)
  - Now: 🟢 KEEP (T-0043) (the `stellarconverter` recipe in `RELIC_BOARD_FX`)
  - Decision:
  - How it should look:
- [ ] **The Codex** · Relic
  - Card: "ACTION: Purge this card to take up to 3 action cards of your choice from the action card discard pile." (source `pok`, `assets/data/relics/pok.json:44`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Crown of Emphidia** · Relic
  - Card: "After you perform a tactical action, you may exhaust this card to explore 1 planet you control. At the end ..." (source `pok`, `assets/data/relics/pok.json:52`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Crown of Thalnos** · Relic
  - Card: "During each combat round, this card's owner may reroll any number of their dice, applying +1 to the results; any ..." (source `pok`, `assets/data/relics/pok.json:61`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **The Obsidian** · Relic
  - Card: "When you gain this card, draw 1 secret objective. You can have 1 additional scored or unscored secret objective." (source `pok`, `assets/data/relics/pok.json:69`)
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **The Prophet's Tears** · Relic
  - Card: "When you research a technology, you may exhaust this card to ignore 1 prerequisite or draw 1 action card." (source `pok`, `assets/data/relics/pok.json:77`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [ ] **The Quantumcore** · Relic
  - Card: "When you gain this card, gain your breakthrough. You have SYNERGY for all technology types." (source `thunders_edge`, `assets/data/relics/te_relics.json:36`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:
- [x] **The Silver Flame** · Relic
  - Card: "The Silver Flame may be exchanged as part of a transaction. ACTION: Roll 1 die and purge this card ..." (source `thunders_edge`, `assets/data/relics/te_relics.json:45`)
  - Now: ⚪ NONE
  - Decision: new
  - How it should look: The designer proposes it (rule P1).
- [ ] **The Triad** · Relic
  - Card: "This card can be readied and spent as if it were a planet card. Its resource and influence values are ..." (source `thunders_edge`, `assets/data/relics/te_relics.json:54`)
  - Now: ⚪ NONE
  - Decision:
  - How it should look:

Asset paths: `assets/data/relics/codexii.json`, `assets/data/relics/codexiv.json`, `assets/data/relics/fake_relics.json`, `assets/data/relics/pok.json`, `assets/data/relics/te_relics.json`.

## Rejected earlier

Automatic and frequent, or nothing happens on the board — the actor never chooses to play them:

- Genesis (Sol flagship): "At the end of the status phase, place 1 infantry..." — automatic, once per round.
- Scavenge (Saar ability): "After you gain control of a planet: Gain 1 trade good." — automatic and frequent.
- Fabrication (Naaz-Rokha ability): an ACTION with no board effect.
- E-Res Siphons (Jol-Nar tech): "After another player activates a system that contains 1 or more of your ships, gain 4 trade goods." — automatic and frequent.

## Your own ideas

Describe the moment in one line; the orchestrator turns it into a motif.

- [ ] ...
- [ ] ...
