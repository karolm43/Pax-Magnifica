# Faction animations — per-faction decision sheet (2026-12-05)

Tick what to animate. The sheet lists, faction by faction, every component that could get an
animation: what the card does (quoted from `assets/`), and where its animation stands today.

**How to choose.** Tick `[x]` on the line of a component that should get an animation (any line,
including one that says no animation now). On a line that is already animated, write `redraw` or `drop`
after it instead, or leave it alone to keep it. After the sheet comes back, the orchestrator writes the
tickets: a `builder` ticket for the engine facts first, then a `designer` ticket of 3–4 animations.

Rules for every drawing (user, 2026-12-04): strength follows the card's effect, never more pieces than
the card moves; colours from `assets/factions/<faction>.png`; real unit sprites in the player's colour;
the hero always has an animation, besides it only the coolest things the faction is known for.

Sources: live recipes and where they fire come from `frontend/src/pages/DevFxPage.catalog.ts` reading
`signatureFx.ts` (`SIGNATURE_FX`), `heroBoardFx.ts` (`HERO_BOARD_FX`, `TIDE_BOARD_FX`, `DIVE_BOARD_FX`,
`ICON_BOARD_FX`, `CRIMSON_BOARD_FX`, `RALNEL_BOARD_FX`, `OBSIDIAN_BOARD_FX`, `TOKEN_BOARD_FX`,
`TETHER_BOARD_FX`, `RELIC_BOARD_FX`). Component lists and texts come from `assets/data` through
`assets/enabled_sources.json` (base, pok, codex1–4, thunders_edge only). Motifs of the pending redraws
come from `docs/ANIMATIONS_LORE.md`; verdicts from `T-0043`; the engine facts from `T-0064`. Card texts
are quoted from `assets/` only: a printed window and its effect are joined with a colon, "..." marks a
cut and never an invented word. Every animation can be watched at `/dev/fx`.

## Legend

Every line reads `**Component** · type · animation: state · notes`, and the nested line
under it holds the card text quoted from `assets/`. `redraw` and `drop` are written after the line, not
into a column, and they only matter for a line that is animated already.

**Animation now**

| Mark | Meaning |
|---|---|
| `done (T-xxxx)` | redrawn and final — the ticket that changed it |
| `keep` | live, accepted, nothing to do |
| `redraw (motif)` | live, waiting for the designer; the brackets hold the planned motif |
| `removed (T-xxxx)` | the recipe was deleted — the component stays in the game |
| `no animation` | nothing to draw (the dash of the earlier drafts) |

**Extra marks in Notes**

| Mark | Meaning |
|---|---|
| `engine ready` | the facts the animation needs are already sent by the engine (T-0064): Devotion, Van Hauge, Vortex, Pillage, Harrow, Quash |
| `recommended` | the orchestrator's recommendation: Pillage, Vortex, Devotion, Harrow, War Funding, Spatial Conduit Cylinder, Blackshade Infiltrator |
| `rejected` | automatic and frequent, or nothing happens on the board (see "Rejected earlier") |
| `needs battle version` | it can fire during combat but only has a map version: Bastion hero, Mentak hero, Sundered |
| `battle` | plays inside the battle window |

## Totals

| Bucket | Count |
|---|---|
| Live animations (main game) | 81 (28 signatures, 33 heroes, 4 tokens, 16 moments and the relic) |
| Keep | 52 |
| Redrawn — `done` | 9 (T-0057: 7, T-0063: 2) |
| Waiting for a redraw | 20 (9 heroes, 6 signatures, 5 moments) |
| Removed | 5 (`subatomic`, `nanomachines`, `deepwroughtbt` in T-0054; `galvanize`, `miniaturize` in T-0065) |
| Factions without an animation | 0 (all 30 have at least two) |
| Faction sections | 30 (Firmament and Obsidian share one; Keleres has all three heroes) |
| Not in the main game | 1 hero key: `redcreusshero` "A Tall Stranger", Liberation of Ordian (T-0072) |
| Lines in the sheet | 367 — 86 of them animated (81 live + 5 removed), 281 with `no animation` |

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

## Arborec

- [ ] **Mitosis** · Ability · animation: keep · Plays on a planet you control.
  - "At the start of the status phase: Place 1 infantry from your reinforcements on any planet you control."
- [ ] **Bioplasmosis (`bio`)** · Faction tech · animation: no animation
  - "At the end of the status phase, you may remove any number of infantry ... and place them on ... planets ... in the same or adjacent systems."
- [ ] **Letani Warrior II (`lw2`)** · Faction tech · animation: no animation
  - Unit upgrade: "Cost 1(x2), Combat 7 ... After this unit is destroyed, roll 1 die. If the result is 6 or greater..."
- [ ] **Duha Menaimon** · Flagship · animation: no animation
  - "After you activate this system, you may produce up to 5 units in this system."
- [ ] **Letani Behemoth** · Mech · animation: no animation
  - "DEPLOY: When you would use your Mitosis faction ability, you may replace 1 of your infantry with 1 mech..."
- [ ] **Letani Miasmiala** · Hero · animation: keep · Plays after the production decision, when the player knows what grew.
  - "ACTION: Produce any number of units in any number of systems that contain 1 or more of your ground forces."
- [ ] **Dirzuga Rophal** · Commander · animation: no animation
  - "After another player activates a system that contains 1 or more of your units that have PRODUCTION: You may produce 1 unit..."
- [ ] **Letani Ospha** · Agent · animation: no animation
  - "ACTION: Exhaust this card and choose a player's non-fighter ship; that player may replace that ship with one..."
- [ ] **Stymie** · Promissory note · animation: no animation
  - "After another player moves ships into a system that contains 1 or more of your units: You may place 1 command token..."
- [ ] **Psychospore (`arborecbt`)** · Breakthrough · animation: no animation
  - "ACTION: Exhaust this card to remove a command token from a system that contains 1 or more of your infantry..."

Asset paths: `assets/data/factions/base.json:3` (faction block).

## Argent

- [ ] **Zeal** · Ability · animation: no animation
  - "You always vote first during the agenda phase. When you cast at least 1 vote, cast 1 additional vote for each player..."
- [ ] **Raid Formation** · Ability · animation: done (T-0057) · battle
  - "for each hit produced in excess of your opponent's fighters, choose 1 of your opponent's ships that has SUSTAIN DAMAGE to become damaged."
- [ ] **Aerie Hololattice (`ah`)** · Faction tech · animation: no animation
  - "Other players cannot move ships through systems that contain your structures..."
- [ ] **Strike Wing Alpha II (`swa2`)** · Faction tech · animation: no animation
  - "ANTI-FIGHTER BARRAGE 6(x3) ... each result of 9 or 10 also destroys 1 of your opponent's infantry in the space area..."
- [ ] **Quetzecoatl** · Flagship · animation: no animation
  - "Other players cannot use space cannon against your ships in this system."
- [ ] **Aerie Sentinel** · Mech · animation: no animation
  - "This unit does not count against capacity if it is being transported..."
- [ ] **Mirik Aun Sissiri** · Hero · animation: redraw (a flock of ships swirling as one and settling on each command token) · The DNA helix is a pun on "Helix Protocol"; the Shikrai are birds.
  - "ACTION: Move any number of your ships from any systems to any number of other systems that contain 1 of your command tokens..."
- [ ] **Trrakan Aun Zulok** · Commander · animation: no animation
  - "When 1 or more of your units make a roll for a unit ability: You may choose 1 of those units to roll 1 additional die."
- [ ] **Trilossa Aun Mirik** · Agent · animation: no animation
  - "When a player produces ground forces in a system: You may exhaust this card; that player may place those units on any planets they control..."
- [ ] **Strike Wing Ambuscade** · Promissory note · animation: no animation
  - "When 1 or more of your units make a roll for a unit ability: Choose 1 of those units to roll 1 additional die."
- [ ] **Wing Transfer (`argentbt`)** · Breakthrough · animation: no animation
  - "When you activate a system that contains only your units, you may place command tokens from your reinforcements into any systems adjacent..."

Asset paths: `assets/data/factions/pok.json:3` (faction block).

## Bastion

- [ ] **Liberate** · Ability · animation: keep
  - "When you gain control of a planet: Ready that planet if it contains a number of your infantry equal to or greater than its resource value; otherwise place 1 infantry."
- [ ] **Galvanize** · Ability · animation: removed (T-0065) · The galvanize-token moment was an electricity pun; the ability itself is untouched.
  - "Galvanized units roll 1 additional die for combat rolls and unit abilities..."
- [ ] **Phoenix Standard** · Ability · animation: no animation
  - "At the end of combat: You may galvanize 1 of your units that participated."
- [ ] **Proxima Targeting VI (`proxima`)** · Faction tech · animation: no animation
  - "Cancel 1 hit produced by BOMBARDMENT rolls made against your ground forces for each of your galvanized units present."
- [ ] **4X41C "Helios" V2 (`helios2`)** · Faction tech · animation: no animation
  - "This unit's PRODUCTION value is equal to 4 more than the resource value of this planet."
- [ ] **The Egeiro** · Flagship · animation: no animation
  - "Apply +1 to the result of each of this unit's combat rolls for each non-home system that contains a planet you control."
- [ ] **A3 Valiance** · Mech · animation: no animation
  - "When this unit is destroyed, if it was galvanized, galvanize up to 3 of your infantry in its system."
- [ ] **Lyra Keen** · Hero · animation: redraw (the two Seraph silhouettes or the Bastion crest instead of the bird) · needs battle version: it fires when a unit dies in combat.
  - "When one of your galvanized units is destroyed ... roll 1 die for each unit in its system that belongs to another player ... destroy that unit."
- [ ] **Nip and Tuck** · Commander · animation: no animation
  - "At any time: Your action cards cannot be canceled by 'Sabotage' action cards. The Nekro Virus cannot place assimilator tokens on your components."
- [ ] **Dame Briar** · Agent · animation: no animation
  - "When a player's unit is destroyed: You may exhaust this card to galvanize another of that player's units..."
- [ ] **Raise the Standard** · Promissory note · animation: no animation
  - "At the end of a combat: Galvanize 1 of your units that participated."
- [ ] **The Icon (`bastionbt`)** · Breakthrough · animation: redraw (white iron standard on the spire, ships streaming to it, no phoenix) · The standard is sourced (`cardLore.ts:439`); the phoenix is Earth myth.
  - "When you produce ships, you may exhaust this card to place those ships in a system that contains 1 of your command tokens, at least 1 of your ground forces..."

Asset paths: `assets/data/factions/te_factions.json:3` (faction block).

## Cabal

- [ ] **Devour** · Ability · animation: keep · battle
  - "Capture your opponent's non-structure units that are destroyed during combat."
- [ ] **Amalgamation** · Ability · animation: no animation
  - "When you produce a unit, you may return 1 captured unit of that type to produce that unit without spending resources."
- [ ] **Riftmeld** · Ability · animation: no animation
  - "When you research a unit upgrade technology, you may return 1 captured unit of that type to ignore all of that technology's prerequisites."
- [ ] **Dimensional Tear II (`dt2`)** · Faction tech · animation: no animation
  - "PRODUCTION 7. This system is a gravity rift; your ships do not roll for this gravity rift..."
- [ ] **Vortex (`vtx`)** · Faction tech · animation: no animation · engine ready, recommended. Map. Idea: the Cabal's dark maw opens over the system and one rival sprite is pulled in.
  - "ACTION: Exhaust this card to choose another player's non-structure unit in a system that is adjacent to 1 or more of your space docks. Capture 1 unit of that type..."
- [ ] **The Terror Between** · Flagship · animation: no animation
  - "Capture all other non-structure units that are destroyed in this system, including your own."
- [ ] **Reanimator** · Mech · animation: no animation
  - "When your infantry on this planet are destroyed, place them on your faction sheet; those units are captured."
- [ ] **It Feeds on Carrion** · Hero · animation: keep
  - "ACTION: Each other player rolls a die for each of his non-fighter ships that are in or adjacent to a system that contains a dimensional tear..."
- [ ] **That Which Molds Flesh** · Commander · animation: no animation
  - "When you produce fighter or infantry units: Up to 2 of those units do not count against your PRODUCTION limit."
- [ ] **The Stillness of Stars** · Agent · animation: no animation
  - "After another player replenishes commodities: You may exhaust this card to convert their commodities to trade goods and capture 1 unit..."
- [ ] **Crucible** · Promissory note · animation: no animation
  - "After you activate a system: Your ships do not roll for gravity rifts during this movement..."
- [ ] **Al'raith Ix Ianovar (`cabalbt`)** · Breakthrough · animation: no animation
  - "This breakthrough causes The Fracture to enter play without a roll, if it is not already in play."

Asset paths: `assets/data/factions/pok.json:39` (faction block).

## Creuss

- [ ] **Quantum Entanglement** · Ability · animation: no animation
  - "You treat all systems that contain either an alpha or beta wormhole as adjacent to each other..."
- [ ] **Slipstream** · Ability · animation: no animation
  - "During your tactical actions: Apply +1 to the move value of each of your ships that starts its movement in your home system..."
- [ ] **Creuss Gate** · Ability · animation: no animation
  - "place the Creuss Gate (tile 17) where your home system would normally be placed. The Creuss Gate system is not a home system."
- [ ] **Dimensional Splicer (`ds`)** · Faction tech · animation: keep · battle
  - "At the start of space combat in a system that contains a wormhole and 1 or more of your ships, you may produce 1 hit..."
- [ ] **Wormhole Generator (`wg`)** · Faction tech · animation: no animation · The token it places is the animation — see the four wormhole token lines below.
  - "ACTION: Exhaust this card to place or move a Creuss wormhole token into either a system that contains a planet you control..."
- [ ] **Wormhole token alpha (`creussalpha`)** · Token · animation: keep
  - "place or move a Creuss wormhole token into ... a system that contains a planet you control" (Wormhole Generator)
- [ ] **Wormhole token beta (`creussbeta`)** · Token · animation: keep
  - Same trigger, beta wormhole.
- [ ] **Wormhole token gamma (`creussgamma`)** · Token · animation: keep
  - Same trigger, gamma wormhole.
- [ ] **Wormhole token delta (`whdelta`)** · Token · animation: keep · Moves with the flagship.
  - "This ship's system contains a delta wormhole." (Hil Colish)
- [ ] **Hil Colish** · Flagship · animation: no animation · The delta token is the animation.
  - "This ship's system contains a delta wormhole. During movement, this ship may move before or after your other ships."
- [ ] **Icarus Drive** · Mech · animation: no animation · The placed token is the animation.
  - "After any player activates a system, you may remove this unit from the game board to place or move a Creuss wormhole token into this system."
- [ ] **Riftwalker Meian** · Hero · animation: keep
  - "ACTION: Swap the positions of any 2 non-Fracture systems that contain wormholes or your units..."
- [ ] **Sai Seravus** · Commander · animation: no animation
  - "After your ships move: For each ship that has a capacity value and moved through 1 or more wormholes, you may place 1 fighter..."
- [ ] **Emissary Taivra** · Agent · animation: no animation
  - "After a player activates a system that contains a non-delta wormhole: ... that system is adjacent to all other systems that contain a wormhole..."
- [ ] **Creuss Iff** · Promissory note · animation: no animation · The placed token is the animation.
  - "At the start of your turn during the action phase: Place or move a Creuss wormhole token..."
- [ ] **Particle Synthesis (`ghostbt`)** · Breakthrough · animation: no animation
  - "Each wormhole in a system that contains your ships gains PRODUCTION 1 as if it were a unit you control."

Asset paths: `assets/data/factions/base.json:66` (faction block).

## Crimson

- [ ] **Sundered** · Ability · animation: redraw (the intruders' hulls shredding into red static) · needs battle version: units can be placed there in a combat. Claws were the N'orr's.
  - "You cannot use wormholes other than epsilon wormholes. Other players' units that move or are placed into your home system are destroyed."
- [ ] **Incursion** · Ability · animation: no animation · Animated as the four breach moments below.
  - "When you activate a system that contains a breach, you may flip that breach; systems that contain active breaches are adjacent."
- [ ] **The Sorrow** · Ability · animation: no animation
  - "place The Sorrow (tile 94) where your home system would be placed, and place an inactive breach in it."
- [ ] **Subatomic Splicer (`subatomic`)** · Faction tech · animation: removed (T-0054) · Idea if it returns: a ship re-forming in the breach light over the home dock.
  - "When one of your ships is destroyed, you may produce a ship of the same type at a space dock in your home system."
- [ ] **Exile II (`exile2`)** · Faction tech · animation: no animation · The breach token is the animation.
  - "ANTI-FIGHTER BARRAGE 6 (x3). At the end of any player's combat ... you may place 1 active or inactive breach in that system."
- [ ] **Quietus** · Flagship · animation: no animation
  - "While this unit is in a system that contains an active breach, other players' units in systems with active breaches lose all of their unit abilities."
- [ ] **Revenant** · Mech · animation: no animation
  - "DEPLOY: During the 'Commit Ground Forces' step ... in a system that contains an active breach, you may commit 1 mech..."
- [ ] **Homesick Phantom (`crimsonhero`)** · Hero · animation: keep · One drawing; the codex4 printing "A Tall Stranger" is Liberation of Ordian only (T-0072) and is not in this sheet.
  - "When you produce ships, you may place any of those ships onto this card. At the start of a space combat, you may purge this card..."
- [ ] **Ahk Ravin** · Agent · animation: redraw (two identical ship echoes swapping in a red shimmer) · Mirrorswap moment. No glass plane: the card is a positions swap, duplication is theirs.
  - "ACTION: Exhaust this card to choose 1 player. That player may swap the position of 2 of their ships in any systems..."
- [ ] **Ahk Siever** · Commander · animation: no animation
  - "At the end of a combat between any players: Gain 1 commodity or convert 1 of your commodities to a trade good."
- [ ] **Sever** · Promissory note · animation: redraw (a crimson shear line cutting the wormhole mouth) · The straight blade was a pun and belongs to the Obsidian.
  - "ACTION: ... place the sever token in a system that contains your units; wormholes in that system have no effect during movement."
- [ ] **Resonance Generator (`crimsonbt`)** · Breakthrough · animation: no animation · The breach token is the animation.
  - "ACTION: Exhaust this card to flip any breach or place an active breach in a non-home system that contains your units."
- [ ] **Breach token — open (`breachopen`)** · Moment · animation: keep
  - "place an inactive breach in it" (Incursion, The Sorrow)
- [ ] **Breach token — ignite (`breachignite`)** · Moment · animation: keep
  - "you may flip that breach; systems that contain active breaches are adjacent" (Incursion)
- [ ] **Breach token — quiet (`breachquiet`)** · Moment · animation: keep
  - The breach flips back and the fire dies.
- [ ] **Breach token — seal (`breachseal`)** · Moment · animation: keep
  - "any player with ships in a system that contains an active breach may remove that breach" (Incursion)

Asset paths: `assets/data/factions/te_factions.json:242` (faction block).

## Deepwrought

- [ ] **Research Team** · Ability · animation: no animation
  - "When ground forces are committed: If your units on that planet are not already coexisting, you may choose for your units to coexist."
- [ ] **Oceanbound** · Ability · animation: keep · Plays as the `tide` moment: the water rises where coexistence begins.
  - "When your units begin coexisting on a planet: gain an ocean card and ready it."
- [ ] **Hydrothermal Mining (`hydrothermal`)** · Faction tech · animation: no animation
  - "At the start of the status phase, gain 1 trade good for each ocean card in play."
- [ ] **Radical Advancement (`radical`)** · Faction tech · animation: no animation
  - "At the start of the status phase, you may replace one of your non-unit upgrade technologies with a technology of the same color..."
- [ ] **D.W.S. Luminous** · Flagship · animation: no animation
  - "This ship can move through systems that contain your units ... apply +1 to its move value for each of those systems."
- [ ] **Eanautic** · Mech · animation: keep · Plays as the `dive` moment.
  - "When another player activates this system, if this unit is coexisting, you may move it and any of your infantry ... to a planet you control in your home system."
- [ ] **Ta Zern** · Hero · animation: keep
  - "ACTION: Purge this card and a non-unit upgrade technology you own ... each player that purged a technology they owned researches another technology."
- [ ] **Aello** · Commander · animation: no animation
  - "When another player spends resources to research a technology: That player may reduce the cost by 1..."
- [ ] **Doctor Carrina** · Agent · animation: no animation
  - "When another player researches a technology: You may exhaust this card to allow that player to ignore 1 prerequisite..."
- [ ] **Share Knowledge** · Promissory note · animation: no animation
  - "ACTION: Place this card faceup in your play area and gain 1 non-faction, non-unit upgrade technology..."
- [ ] **Visionaria Select (`deepwroughtbt`)** · Breakthrough · animation: removed (T-0054) · Idea if it returns: a research dome surfacing, the technology chip rising in its airlock.
  - "ACTION: Exhaust this card to allow each other player to spend 3 trade goods and give you 1 promissory note."

Asset paths: `assets/data/factions/te_factions.json:70` (faction block).

## Empyrean

- [ ] **Voidborn** · Ability · animation: no animation
  - "Nebulae do not affect your ships' movement."
- [ ] **Aetherpassage** · Ability · animation: no animation
  - "After a player activates a system: You may allow that player to move their ships through systems that contain your ships."
- [ ] **Dark Whispers** · Ability · animation: no animation · Both notes are listed below.
  - "During setup, take the additional Empyrean faction promissory note; you have 2 faction promissory notes."
- [ ] **Voidwatch (`vw`)** · Faction tech · animation: no animation
  - "After a player moves ships into a system that contains 1 or more of your units, they must give you 1 promissory note from their hand, if able."
- [ ] **Aetherstream (`as`)** · Faction tech · animation: no animation
  - "After you or one of your neighbors activates a system that is adjacent to an anomaly, you may apply +1 to the move value..."
- [ ] **Dynamo** · Flagship · animation: no animation
  - "After any player's unit in this system or an adjacent system uses SUSTAIN DAMAGE, you may spend 2 influence to repair that unit."
- [ ] **Watcher** · Mech · animation: redraw (the black wing closing over the played card until it turns to dust) · Has a map and a battle version; the eye is the Obsidian's emblem, the Empyrean are faceless.
  - "You may remove this unit from a system that contains or is adjacent to another player's units to cancel an action card played by that player."
- [ ] **Conservator Procyon** · Hero · animation: redraw (a leathery wing folding over the frontier token, no eye) · The mist and the frontier token stay.
  - "ACTION: Place 1 frontier token in each system that does not contain any planets ... explore each frontier token that is in a system that contains 1 or more of your ships."
- [ ] **Xuange** · Commander · animation: no animation
  - "After another player moves ships into a system that contains 1 of your command tokens: You may return that token to your reinforcements."
- [ ] **Acamar** · Agent · animation: no animation
  - "After a player moves ships into a system that does not contain any planets: You may exhaust this card; that player gains 1 command token."
- [ ] **Dark Pact** · Promissory note · animation: no animation
  - "When you give a number of commodities to the Empyrean player equal to your maximum commodity value, you each gain 1 trade good."
- [ ] **Blood Pact** · Promissory note · animation: no animation
  - "When you and the Empyrean player cast votes for the same outcome, cast 4 additional votes for that outcome."
- [ ] **Void Tether (`empyreanbt`)** · Breakthrough · animation: keep · Plays as the `tether` moment.
  - "you may place or move 1 of your void tether tokens onto a border that system shares with another system..."

Asset paths: `assets/data/factions/pok.json:76` (faction block).

## Firmament and Obsidian

One section: the Firmament flips into the Obsidian mid-game, the two share the plots and the sword, and
each side has its own hero.

- [ ] **Plots Within Plots** · Ability (Firmament) · animation: keep · Which plot never shows.
  - "place a facedown plot card into your play area with that player's control token on it."
- [ ] **Puppets of the Blade** · Ability (Firmament) · animation: no animation · The flip itself; the Obsidian's own effects cover what happens after.
  - "ACTION: Purge The Firmament's faction sheet, leaders, planet cards, and promissory note. Then, gain all of the faction components for The Obsidian."
- [ ] **Planesplitter (Firmament) (`planesplitter-firm`)** · Faction tech · animation: no animation
  - "When you gain this card, put The Fracture into play. Flip this card if the Obsidian faction is in play."
- [ ] **Neural Parasite (Firmament) (`parasite-firm`)** · Faction tech · animation: no animation · The Obsidian side of the card is animated below.
  - "At the start of the status phase, you may place 1 infantry from your reinforcements on a planet you control in your home system."
- [ ] **Heaven's Eye** · Flagship (Firmament) · animation: no animation
  - "If the active system contains units that belong to a player who has a control token on 1 of your plots..."
- [ ] **Viper EX-23** · Mech (Firmament) · animation: no animation
  - "When ground forces are committed to this planet, you may choose for your units to coexist..."
- [ ] **Sharsiss** · Hero (Firmament) · animation: done (T-0057) · The serpent is a Druaa, the sword is the Obsidian.
  - "ACTION: Place 1 of your plot cards in play with any other player's control token on it..."
- [ ] **Captain Aroz** · Commander (Firmament) · animation: no animation
  - "At any time: You may treat planets in systems that contain your ships as if you controlled them for the purpose of scoring secret objectives."
- [ ] **Myru Vos** · Agent (Firmament) · animation: no animation
  - "When a player moves ships: You may exhaust this card; if you do, SPACE CANNON cannot be used against those ships."
- [ ] **Black Ops** · Promissory note (Firmament) · animation: no animation
  - "The Firmament may place 1 facedown plot card in their play area with your control token on it."
- [ ] **The Sowing (`firmamentbt`)** · Breakthrough (Firmament) · animation: no animation
  - "you may place up to 3 of your trade goods on this card. Flip this card if you become the Obsidian faction."
- [ ] **Nocturne** · Ability (Obsidian) · animation: no animation
  - "This faction cannot be chosen during setup."
- [ ] **The Blade's Orchestra** · Ability (Obsidian) · animation: keep · Plays as the `orchestra` moment.
  - "Flip your home system, double-sided faction components, and all of your in-play plot cards. Then, ready Cronos Hollow and Tallin Hollow..."
- [ ] **Marionettes** · Ability (Obsidian) · animation: no animation
  - "The player or players whose control tokens are on each plot card are the puppeted players for that plot."
- [ ] **Planesplitter (Obsidian) (`planesplitter-obs`)** · Faction tech · animation: no animation
  - "At the start of your strategic actions, you may move an ingress token into a system that contains or is adjacent to your units."
- [ ] **Neural Parasite (Obsidian) (`parasite-obs`)** · Faction tech · animation: redraw (a violet filament from your infantry's shadow into the rival's) · The needle was a medical icon; the Obsidian are cosmic horror.
  - "At the start of your turn, destroy 1 of another player's infantry in or adjacent to a system that contains your infantry."
- [ ] **Heaven's Hollow** · Flagship (Obsidian) · animation: no animation
  - No printed ability (`te_units.json:275`) — the flipped side of Heaven's Eye.
- [ ] **Viper Hollow** · Mech (Obsidian) · animation: no animation
  - "If this unit was coexisting when this card flipped to this side, gain control of its planet..."
- [ ] **Sharsiss Hollow** · Hero (Obsidian) · animation: done (T-0057)
  - "ACTION: Ready all of your planets. Then, purge this card."
- [ ] **Aroz Hollow** · Commander (Obsidian) · animation: no animation
  - "At any time: Apply +1 to the result of each of your units' combat rolls in The Fracture."
- [ ] **Vos Hollow** · Agent (Obsidian) · animation: no animation
  - "When a player's ship is destroyed during any combat: You may exhaust this card..."
- [ ] **Malevolency** · Promissory note (Obsidian) · animation: no animation
  - "Spend 1 influence to give this card to one of your neighbors; you can use this ability even if you are the Obsidian player."
- [ ] **The Reaping (`obsidianbt`)** · Breakthrough (Obsidian) · animation: no animation
  - "Place 1 trade good from the supply onto this card each time you win a combat against a puppeted player."
- [ ] **Seethe** · Moment (plot card) · animation: redraw (the puppeted player's infantry dissolving in the blisters) · The targets are invisible today; the blisters are the lore's black tar.
  - "When this card is revealed, destroy all units on a non-home planet controlled by the puppeted player."

Asset paths: `assets/data/factions/te_factions.json:131` (Firmament), `assets/data/factions/te_factions.json:198` (Obsidian); the plot cards are in `assets/data/genericcards/firmament_plots.json`.

## Hacan

- [ ] **Masters of Trade** · Ability · animation: no animation
  - "You do not have to spend a command token to resolve the secondary ability of the 'Trade' strategy card."
- [ ] **Guild Ships** · Ability · animation: no animation
  - "You can negotiate transactions with players who are not your neighbor."
- [ ] **Arbiters** · Ability · animation: no animation
  - "When you are negotiating a transaction, action cards can be exchanged as part of that transaction."
- [ ] **Quantum Datahub Node (`qdn`)** · Faction tech · animation: no animation
  - "At the end of the strategy phase, you may spend 1 token from your strategy pool and give another player 3 of your trade goods..."
- [ ] **Production Biomes (`pm`)** · Faction tech · animation: keep
  - "ACTION: Exhaust this card and spend 1 token from your strategy pool to gain 4 trade goods and choose 1 other player; that player gains 2..."
- [ ] **Wrath of Kenara** · Flagship · animation: no animation
  - "After you roll a die during a space combat in this system, you may spend 1 trade good to apply +1 to the result."
- [ ] **Pride of Kenara** · Mech · animation: no animation
  - "This planet's planet card may be traded as part of a transaction..."
- [ ] **Harrugh Gefhara** · Hero · animation: keep
  - "When 1 or more of your units use PRODUCTION: You may reduce the cost of each of your units to 0 during this use of PRODUCTION."
- [ ] **Gila the Silvertongue** · Commander · animation: no animation
  - "When you cast votes: You may spend any number of trade goods; cast 2 additional votes for each trade good spent."
- [ ] **Carth of Golden Sands** · Agent · animation: no animation
  - "During the action phase: You may exhaust this card to gain 2 commodities or replenish another player's commodities."
- [ ] **Trade Convoys** · Promissory note · animation: no animation
  - "While this card is in your play area, you may negotiate transactions with players who are not your neighbor."
- [ ] **Auto-Factories (`hacanbt`)** · Breakthrough · animation: no animation
  - "When you produce 3 or more non-fighter ships, place 1 command token from your reinforcements into your fleet pool."

Asset paths: `assets/data/factions/base.json:134` (faction block).

## Jol-Nar

- [ ] **Fragile** · Ability · animation: no animation
  - "Apply -1 to the result of each of your unit's combat rolls."
- [ ] **Brilliant** · Ability · animation: no animation
  - "When you spend a command token to resolve the secondary ability of the 'Technology' strategy card: You may resolve the primary ability instead."
- [ ] **Analytical** · Ability · animation: no animation
  - "When you research a technology that is not a unit upgrade technology: You may ignore 1 prerequisite."
- [ ] **E-Res Siphons (`ers`)** · Faction tech · animation: no animation · rejected: automatic and frequent.
  - "After another player activates a system that contains 1 or more of your ships, gain 4 trade goods."
- [ ] **Spatial Conduit Cylinder (`scc`)** · Faction tech · animation: no animation · recommended. Map. Idea: thin blue conduits light up from the activated system to every Jol-Nar system.
  - "that system is adjacent to all other systems that contain 1 or more of your units during this activation."
- [ ] **J.N.S. Hylarim** · Flagship · animation: redraw (the dish firing a three-pronged lance, the die burning on the hull) · battle
  - "each result of 9 or 10, before applying modifiers, produces 2 additional hits."
- [ ] **Shield Paling** · Mech · animation: no animation
  - "Your infantry on this planet are not affected by your Fragile faction ability."
- [ ] **Rin, the Master's Legacy** · Hero · animation: redraw (a laboratory tank, technology cards swapping through the water) · The printed circuit was any sci-fi faction.
  - "ACTION: For each non-unit upgrade technology you own, you may replace that technology with any technology of the same color from the deck."
- [ ] **Agnlan Oln** · Commander · animation: no animation
  - "After you roll dice for a unit ability: You may reroll any of those dice."
- [ ] **Doctor Sucaban** · Agent · animation: no animation
  - "You may exhaust this card to allow that player to remove any number of their infantry from the game board..."
- [ ] **Research Agreement** · Promissory note · animation: no animation
  - "After the Jol-Nar player researches a technology that is not a faction technology: Gain that technology."
- [ ] **Specialized Compounds (`jolnarbt`)** · Breakthrough · animation: no animation
  - "you may exhaust a planet that has a technology specialty instead of spending resources..."

Asset paths: `assets/data/factions/base.json:203` (faction block).

## Keleres

One section for all three variants: same abilities, techs, flagship and mech; the hero, the home system
and the Rider note depend on the faction chosen at setup.

- [ ] **The Tribunii** · Ability · animation: no animation
  - "During setup, choose a Keleres hero that corresponds to an unused faction..."
- [ ] **Council Patronage** · Ability · animation: no animation
  - "At the start of the strategy phase: Replenish your commodities, then gain 1 trade good."
- [ ] **Law's Order** · Ability · animation: no animation
  - "At the start of any player's turn: You may spend 1 trade good or 1 commodity to treat all laws as blank until the end of that turn."
- [ ] **I.I.H.Q. Modernization (`iihq`)** · Faction tech · animation: no animation
  - "Gain the Custodia Vigilia planet card and its legendary planet ability card..."
- [ ] **Agency Supply Network (`asn`)** · Faction tech · animation: no animation
  - "When you resolve a unit's PRODUCTION ability, you may resolve another of your unit's PRODUCTION abilities in any system..."
- [ ] **Artemiris** · Flagship · animation: keep
  - "Other players must spend 2 influence to activate the system that contains this ship."
- [ ] **Omniopiares** · Mech · animation: no animation
  - "Other players must spend 1 influence to commit ground forces to the planet that contains this unit."
- [ ] **Kuuasi Aun Jalatai** · Hero (Argent) · animation: keep
  - "Place your flagship and any combination of up to 2 cruisers or destroyers from your reinforcements into the active system."
- [ ] **Harka Leeds** · Hero (Mentak) · animation: done (T-0057)
  - "ACTION: Reveal cards from the action card deck until you reveal 3 action cards that have component actions."
- [ ] **Odlynn Myrr** · Hero (Xxcha) · animation: keep
  - "You may cast up to 6 additional votes on this agenda. Predict aloud an outcome of this agenda..."
- [ ] **Suffi An** · Commander · animation: no animation
  - "After you perform a component action: You may perform an additional action."
- [ ] **Xander Alexin Victori III** · Agent · animation: no animation
  - "At any time: You may exhaust this card to allow any player to spend commodities as if they were trade goods."
- [ ] **Keleres Rider (`riderm`, `riderx`, `ridera`)** · Promissory note · animation: no animation · Three ids, one text.
  - "You cannot vote on this agenda. Predict aloud an outcome of this agenda..."
- [ ] **I.I.H.Q. Modernization (`keleresbt`)** · Breakthrough · animation: no animation · The breakthrough repeats the tech.
  - "gain the Custodia Vigilia planet card and its legendary planet ability card. You are neighbors with all players that have units or control planets in or adjacent to the Mecatol Rex system."

Asset paths: `assets/data/factions/keleres.json:3` (Mentak variant); the Xxcha and Argent variants are the same block at `:65` and `:127`.

## L1Z1X

- [ ] **Assimilate** · Ability · animation: keep
  - "When you gain control of a planet: Replace each PDS and space dock that is on that planet with a matching unit from your reinforcements."
- [ ] **Harrow** · Ability · animation: no animation · engine ready, recommended. Battle. Idea: red Mindnet targeting lines from orbit onto the defender's ground forces.
  - "At the end of each round of ground combat: Your ships in the active system may use their BOMBARDMENT abilities against your opponent's ground forces."
- [ ] **Inheritance Systems (`is`)** · Faction tech · animation: no animation
  - "You may exhaust this card and spend 2 resources when you research a technology; ignore all of that technology's prerequisites."
- [ ] **Super Dreadnought II (`sdn2`)** · Faction tech · animation: no animation
  - Unit upgrade: "Cost 4, Combat 4, Move 2, Capacity 2, SUSTAIN DAMAGE, BOMBARDMENT 4..."
- [ ] **[0.0.1]** · Flagship · animation: no animation
  - "hits produced by this ship and by your dreadnoughts in this system must be assigned to non-fighter ships if able."
- [ ] **Annihilator** · Mech · animation: no animation
  - "While not participating in ground combat, this unit can use its BOMBARDMENT ability on planets in its system as if it were a ship."
- [ ] **The Helmsman** · Hero · animation: done (T-0057)
  - "ACTION: Choose 1 system that does not contain other players' ships; you may move your flagship and any number of your dreadnoughts..."
- [ ] **2RAM** · Commander · animation: no animation
  - "At any time: Units that have PLANETARY SHIELD do not prevent you from using BOMBARDMENT."
- [ ] **I48S** · Agent · animation: no animation
  - "After a player activates a system: You may exhaust this card to allow that player to replace 1 of their infantry in the active system with 1 mech..."
- [ ] **Cybernetic Enhancements** · Promissory note · animation: no animation
  - "When you gain command tokens during the status phase: Gain 1 additional command token."
- [ ] **Fealty Uplink (`l1z1xbt`)** · Breakthrough · animation: no animation
  - "When you gain control of a planet, place infantry from your reinforcements equal to that planet's influence value on that planet."

Asset paths: `assets/data/factions/base.json:274` (faction block).

## Letnev

- [ ] **Munitions Reserves** · Ability · animation: redraw (two spent trade goods turning into two shells) · battle; the shell casings were a generic military icon.
  - "At the start of each round of space combat: You may spend 2 trade goods to re-roll any number of your dice during that combat round."
- [ ] **Armada** · Ability · animation: no animation
  - "The maximum number of non-fighter ships you can have in each system is equal to 2 more than the number of tokens in your fleet pool."
- [ ] **L4 Disruptors (`l4`)** · Faction tech · animation: no animation
  - "During an invasion, units cannot use SPACE CANNON against your units."
- [ ] **Non-Euclidean Shielding (`nes`)** · Faction tech · animation: no animation
  - "When 1 of your units uses SUSTAIN DAMAGE, cancel 2 hits instead of 1."
- [ ] **Arc Secundus** · Flagship · animation: no animation
  - "Other players' units in this system lose PLANETARY SHIELD. At the start of each space combat round, repair this ship."
- [ ] **Dunlain Reaper** · Mech · animation: no animation · Optional. Battle. Idea: armour plates close over one infantry and it stands up as the mech.
  - "DEPLOY: At the start of a round of ground combat, you may spend 2 resources to replace 1 of your infantry in that combat with 1 mech."
- [ ] **Darktalon Treilla** · Hero · animation: redraw (rank after rank of ship shadows filling the system) · The reticle was a stock lock-on; the shadows stay.
  - "the number of non-fighter ships you can have in systems is not limited by laws or by the number of command tokens in your fleet pool during this game round."
- [ ] **Rear Admiral Farran** · Commander · animation: no animation
  - "After 1 of your units uses SUSTAIN DAMAGE: You may gain 1 trade good."
- [ ] **Viscount Unlenn** · Agent · animation: no animation
  - "At the start of a space combat round: You may exhaust this card to choose 1 ship in the active system; that ship rolls 1 additional die..."
- [ ] **War Funding** · Promissory note · animation: no animation · recommended. Battle. Idea: the rival's dice are swept back up and fall again.
  - "After you and your opponent roll dice during space combat: You may reroll all of your opponent's dice. You may reroll any number of your dice."
- [ ] **Gravleash Maneuvers (`letnevbt`)** · Breakthrough · animation: no animation
  - "apply +X to the results of 1 of your ship's rolls, where X is the number of ship types you have in the combat..."

Asset paths: `assets/data/factions/base.json:341` (faction block).

## Mahact

- [ ] **Edict** · Ability · animation: keep · battle
  - "When you win a combat: Place 1 command token from your opponent's reinforcements in your fleet pool..."
- [ ] **Imperia** · Ability · animation: no animation
  - "While another player's command token is in your fleet pool, you can use the ability of that player's commander, if it is unlocked."
- [ ] **Hubris** · Ability · animation: no animation
  - "During setup, purge your 'Alliance' promissory note..."
- [ ] **Crimson Legionnaire II (`cl2`)** · Faction tech · animation: no animation
  - "After this unit is destroyed, gain 1 commodity or convert 1 of your commodities to a trade good..."
- [ ] **Genetic Recombination (`gr`)** · Faction tech · animation: no animation
  - "that player must cast at least 1 vote for an outcome of your choice or remove 1 token from their fleet pool..."
- [ ] **Arvicon Rex** · Flagship · animation: no animation
  - "During combat against an opponent whose command token is not in your fleet pool, apply +2 to the results of this unit's combat rolls."
- [ ] **Starlancer** · Mech · animation: no animation
  - "After a player whose command token is in your fleet pool activates this system, you may spend their token from your fleet pool to end their turn..."
- [ ] **Airo Shir Aur** · Hero · animation: keep
  - "ACTION: Move all units in the space area of any system to an adjacent system that contains a different player's ships..."
- [ ] **Il Na Viroset** · Commander · animation: no animation
  - "During your tactical actions: you can activate systems that contain your command tokens..."
- [ ] **Jae Mir Kan** · Agent · animation: no animation
  - "When you would spend a command token during the secondary ability of a strategic action: You may exhaust this card..."
- [ ] **Scepter of Dominion** · Promissory note · animation: no animation
  - "each other player who has a token on the Mahact player's command sheet places a token from their reinforcements in that system."
- [ ] **Vaults of the Heir (`mahactbt`)** · Breakthrough · animation: no animation
  - "ACTION: Exhaust this card and purge 1 of your technologies to gain 1 relic."

Asset paths: `assets/data/factions/pok.json:111` (faction block).

## Mentak

- [ ] **Ambush** · Ability · animation: done (T-0057) · battle
  - "At the start of a space combat: You may roll 1 die for each of up to 2 of your cruisers or destroyers in the system."
- [ ] **Pillage** · Ability · animation: no animation · engine ready, recommended. Map. Idea: a grappling line from the Mentak fleet snatches coins out of the neighbour's flow.
  - "After 1 of your neighbors gains trade goods or resolves a transaction: If they have 3 or more trade goods, you may take 1 of their trade goods..."
- [ ] **Mirror Computing (`mc`)** · Faction tech · animation: no animation
  - "When you spend trade goods, each trade good is worth 2 resources or influence instead of 1."
- [ ] **Salvage Operations (`so`)** · Faction tech · animation: no animation
  - "After you win or lose a space combat, gain 1 trade good; if you won the combat, you may also produce 1 ship..."
- [ ] **Fourth Moon** · Flagship · animation: no animation
  - "Other players' ships in this system cannot use SUSTAIN DAMAGE."
- [ ] **Moll Terminus** · Mech · animation: no animation
  - "Other players' ground forces on this planet cannot use SUSTAIN DAMAGE."
- [ ] **Ipswitch, Loose Cannon** · Hero · animation: redraw (a wreck's plates pulled across on chains, re-welded in Mentak orange) · needs battle version: it fires at combat start. Hooks were genre pirates.
  - "for each other player's ship that is destroyed during this combat, place 1 ship of that type from your reinforcements in the active system."
- [ ] **S'ula Mentarion** · Commander · animation: no animation
  - "After you win a space combat: You may force your opponent to give you 1 promissory note from their hand."
- [ ] **Suffi An** · Agent · animation: no animation
  - "After the Pillage faction ability is used against another player: You may exhaust this card..."
- [ ] **Promise of Protection** · Promissory note · animation: no animation
  - "the Mentak player cannot use their Pillage faction ability against you."
- [ ] **The Table's Grace (`mentakbt`)** · Breakthrough · animation: no animation
  - "If you have the Cruiser II unit upgrade technology, flip this card and place it on top of Cruiser II."

Asset paths: `assets/data/factions/base.json:407` (faction block).

## Muaat

- [ ] **Star Forge** · Ability · animation: keep
  - "ACTION: Spend 1 token from your strategy pool to place either 2 fighters or 1 destroyer ... in a system that contains 1 or more of your war suns."
- [ ] **Gashlai Physiology** · Ability · animation: no animation
  - "Your ships can move through supernovas."
- [ ] **Prototype War Sun II (`pws2`)** · Faction tech · animation: no animation · The war sun itself is a base unit.
  - Unit upgrade: "Cost 10, Combat 3(x3), Move 3, Capacity 6, SUSTAIN DAMAGE, BOMBARDMENT 3(x3)..."
- [ ] **Magmus Reactor (`mr`)** · Faction tech · animation: no animation
  - "Each supernova that contains 1 or more of your units gains the PRODUCTION 5 ability as if it were 1 of your units."
- [ ] **The Inferno** · Flagship · animation: no animation
  - "ACTION: Spend 1 token from your strategy pool to place 1 cruiser in this unit's system."
- [ ] **Ember Colossus** · Mech · animation: no animation
  - "When you use your Star Forge faction ability in this system or an adjacent system, you may place 1 infantry ... with this unit."
- [ ] **Adjudicator Ba'al** · Hero · animation: keep
  - "You may destroy all other players' units in that system and replace that system tile with the Muaat supernova tile."
- [ ] **Magmus** · Commander · animation: no animation
  - "After you spend a token from your strategy pool: You may gain 1 trade good."
- [ ] **Umbat** · Agent · animation: no animation
  - "that player may produce up to 2 units that each have a cost of 4 or less in a system that contains one of their war suns or their flagship."
- [ ] **Fires of the Gashlai** · Promissory note · animation: no animation
  - "gain your war sun unit upgrade technology card."
- [ ] **Stellar Genesis (`muaatbt`)** · Breakthrough · animation: no animation
  - "place the Avernus planet token into a non-home system that is adjacent to a planet you control; gain control and ready it."

Asset paths: `assets/data/factions/base.json:475` (faction block).

## Naalu

- [ ] **Telepathic** · Ability · animation: no animation
  - "At the end of the strategy phase: Place the Naalu '0' token on your strategy card; you are first in initiative order."
- [ ] **Foresight** · Ability · animation: keep
  - "You may place 1 token from your strategy pool in an adjacent system ... move your ships from the active system into that system."
- [ ] **Neuroglaive (`ng`)** · Faction tech · animation: no animation
  - "that player removes 1 token from their fleet pool and returns it to their reinforcements."
- [ ] **Hybrid Crystal Fighter II (`hcf2`)** · Faction tech · animation: no animation
  - Unit upgrade: "Cost 1(x2), Combat 7, Move 2. This unit may move without being transported..."
- [ ] **Matriarch** · Flagship · animation: no animation
  - "During an invasion in this system, you may commit fighters to planets as if they were ground forces."
- [ ] **Iconoclast TE** · Mech · animation: no animation
  - "DEPLOY: When another player gains a relic, place 1 mech on any planet you control."
- [ ] **The Oracle** · Hero · animation: keep
  - "At the end of the status phase: You may force each other player to give you 1 promissory note from their hand."
- [ ] **M'aban** · Commander · animation: no animation
  - "You may look at your neighbors' hands of promissory notes and the top and bottom card of the agenda deck."
- [ ] **Z'eu** · Agent · animation: no animation
  - "After any player's command token is placed in a system: You may exhaust this card to return that token to that player's reinforcements."
- [ ] **Gift of Prescience** · Promissory note · animation: no animation
  - "place the Naalu '0' token on your strategy card; you are the first in initiative order."
- [ ] **Mindsieve (`naalubt`)** · Breakthrough · animation: no animation
  - "you may give them a promissory note to resolve it without spending a command token."

Asset paths: `assets/data/factions/base.json:540` (faction block).

## Naaz-Rokha

- [ ] **Distant Suns** · Ability · animation: no animation
  - "When you explore a planet that contains 1 of your mechs: You may draw 1 additional card; choose 1 to resolve and discard the rest."
- [ ] **Fabrication** · Ability · animation: no animation · rejected: an ACTION with nothing on the board.
  - "ACTION: Either purge 2 of your relic fragments of the same type to gain 1 relic or purge 1 of your relic fragments to gain 1 command token."
- [ ] **Pre-Fab Arcologies (`pfa`)** · Faction tech · animation: no animation
  - "After you explore a planet, ready that planet."
- [ ] **Supercharge (`sc`)** · Faction tech · animation: no animation
  - "At the start of a combat round, you may exhaust this card to apply +1 to the result of each of your unit's combat rolls..."
- [ ] **Visz El Vir** · Flagship · animation: no animation
  - "Your mechs in this system roll 1 additional die during combat."
- [ ] **Eidolon / Z-Grav Eidolon** · Mech · animation: done (T-0057) · battle
  - "If this unit is in the space area of the active system at the start of a space combat, flip this card."
- [ ] **Hesh and Prit** · Hero · animation: keep
  - "ACTION: Gain 1 relic and perform the secondary ability of up to 2 readied or unchosen strategy cards..."
- [ ] **Dart and Tai** · Commander · animation: no animation
  - "After you gain control of a planet that was controlled by another player: You may explore that planet."
- [ ] **Garv and Gunn** · Agent · animation: no animation
  - "At the end of a player's turn: You may exhaust this card to allow that player to explore 1 of their planets."
- [ ] **Black Market Forgery** · Promissory note · animation: no animation
  - "ACTION: Purge 2 of your relic fragments of the same type to gain 1 relic."
- [ ] **Absolute Synergy (`naazbt`)** · Breakthrough · animation: no animation
  - "When you have 4 mechs in the same system, you may return 3 of those mechs to your reinforcements to flip this card..."

Asset paths: `assets/data/factions/pok.json:189` (faction block).

## Nekro

- [ ] **Galactic Threat** · Ability · animation: no animation
  - "You cannot vote on agendas. Once per agenda phase, after an agenda is revealed: You may predict aloud the outcome of that agenda..."
- [ ] **Technological Singularity** · Ability · animation: keep · battle
  - "Once per combat, after 1 of your opponent's units is destroyed: You may gain 1 technology that is owned by that player."
- [ ] **Propagation** · Ability · animation: no animation
  - "You cannot research technology. When you would research a technology: Gain 3 command tokens instead."
- [ ] **Valefar Assimilator X (`vax`)** · Faction tech · animation: no animation
  - "you may place the 'X' assimilator token on a faction technology owned by that player instead..."
- [ ] **Valefar Assimilator Y (`vay`)** · Faction tech · animation: no animation
  - Same text with the "Y" token.
- [ ] **The Alastor** · Flagship · animation: no animation
  - "At the start of a space combat, choose any number of your ground forces in this system to participate in that combat as if they were ships."
- [ ] **Mordred** · Mech · animation: no animation
  - "During combat against an opponent who has an 'X' or 'Y' token on 1 or more of their technologies, apply +2..."
- [ ] **UNIT.DSGN.FLAYESH** · Hero · animation: keep
  - "ACTION: Choose a planet that has a technology specialty ... Destroy any other player's units on that planet. Gain trade goods ... and gain 1 technology..."
- [ ] **Nekro Acidos** · Commander · animation: no animation
  - "After you gain a technology: You may draw 1 action card."
- [ ] **Nekro Malleon** · Agent · animation: no animation
  - "that player may discard 1 action card or spend 1 command token from their command sheet to gain 2 trade goods."
- [ ] **Antivirus** · Promissory note · animation: no animation
  - "the Nekro player cannot use their Technological Singularity faction ability against you."
- [ ] **Valefar Assimilator Z (`nekrobt`)** · Breakthrough · animation: no animation
  - "you may instead place one of your 'Z' assimilator tokens on that player's faction sheet..."

Asset paths: `assets/data/factions/base.json:607` (faction block).

## Nomad

- [ ] **The Company** · Ability · animation: no animation · All three agents are listed below.
  - "During setup, take the 2 additional Nomad faction agents and place them next to your faction sheet; you have 3 agents."
- [ ] **Future Sight** · Ability · animation: no animation
  - "During the Agenda phase, after an outcome that you voted for or predicted is resolved: Gain 1 trade good."
- [ ] **Memoria II (`m2`)** · Faction tech · animation: no animation
  - "You may treat this unit as if it were adjacent to systems that contain one or more of your mechs."
- [ ] **Temporal Command Suite (`tcs`)** · Faction tech · animation: no animation
  - "After any player's agent becomes exhausted, you may exhaust this card to ready that agent..."
- [ ] **Memoria I** · Flagship · animation: no animation
  - "You may treat this unit as if it were adjacent to systems that contain 1 or more of your mechs."
- [ ] **Quantum Manipulator** · Mech · animation: no animation
  - "While this unit is in a space area during combat, you may use its SUSTAIN DAMAGE ability to cancel a hit..."
- [ ] **Ahk-Syl Siven** · Hero · animation: keep
  - "your flagship and units it transports can move out of systems that contain your command tokens during this game round."
- [ ] **The Thundarian** · Agent · animation: keep · battle
  - "hits are not assigned to either player's units. Return to the start of this combat round's 'Roll Dice' step."
- [ ] **Artuno the Betrayer** · Agent · animation: no animation
  - "You may exhaust this card to place an equal number of trade goods on this card..."
- [ ] **Field Marshal Mercer** · Agent · animation: no animation
  - "You may exhaust this card to allow that player to remove up to 2 of their ground forces ... and place them on planets they control..."
- [ ] **Navarch Feng** · Commander · animation: no animation
  - "When you produce: You can produce your flagship without spending resources."
- [ ] **The Cavalry** · Promissory note · animation: no animation
  - "treat 1 of your non-fighter ships as if it has the SUSTAIN DAMAGE ability, combat value, and ANTI-FIGHTER BARRAGE value of the Nomad's flagship."
- [ ] **Thunder's Paradox (`nomadbt`)** · Breakthrough · animation: no animation
  - "At the start of any player's turn, you may exhaust 1 of your agents to ready any other agent."

Asset paths: `assets/data/factions/pok.json:147` (faction block).

## Ral Nel

- [ ] **Survival Instinct** · Ability · animation: keep · Plays as the `survival` moment.
  - "You may move up to 2 of your ships into the active system from adjacent systems that do not contain your command tokens."
- [ ] **Miniaturization** · Ability · animation: removed (T-0065) · The printer scan was a pun on the word.
  - "You may place your structures that are in space areas onto planets you control in their respective systems."
- [ ] **Nanomachines (`nanomachines`)** · Faction tech · animation: removed (T-0054) · Idea if it returns: a PDS assembling out of a lattice of invoice-like tiles.
  - "ACTION: Exhaust this card to place 1 PDS on a planet you control..."
- [ ] **Linkship II (`linkship2`)** · Faction tech · animation: no animation
  - "This unit can use the SPACE CANNON ability of one of your structures in its space area..."
- [ ] **Last Dispatch** · Flagship · animation: keep · Plays as the `dispatch` moment.
  - "When this unit retreats, you may destroy 1 ship in the active system that does not have SUSTAIN DAMAGE."
- [ ] **Alarum** · Mech · animation: no animation
  - "At the end of a round of combat on this planet, you may move up to 2 of your ground forces to this planet from planets in adjacent systems."
- [ ] **Director Nel** · Hero · animation: redraw (the pass marker burning out in carrier noise) · The padlock was a pun on the pass token.
  - "You may choose to no longer be passed; if you do, gain 2 command tokens, draw 1 action card, and purge this card."
- [ ] **Watchful Ojz** · Commander · animation: no animation
  - "Immediately retreat up to 2 of your ships from the active system to an adjacent system..."
- [ ] **Kan Kip Rel** · Agent · animation: no animation
  - "ACTION: Exhaust this card to draw 2 action cards; give 1 of those cards to another player."
- [ ] **Nano-Link Permit** · Promissory note · animation: no animation
  - "You may move your structures from adjacent systems that do not contain your command tokens onto planets you control in the active system."
- [ ] **Data Skimmer (`ralnelbt`)** · Breakthrough · animation: no animation
  - "when other players would discard action cards, they are placed on this card instead."

Asset paths: `assets/data/factions/te_factions.json:308` (faction block).

## Saar

- [ ] **Scavenge** · Ability · animation: no animation · rejected: automatic and frequent.
  - "After you gain control of a planet: Gain 1 trade good."
- [ ] **Nomadic** · Ability · animation: no animation
  - "You can score objectives even if you do not control the planets in your home system."
- [ ] **Floating Factory II (`ffac2`)** · Faction tech · animation: no animation
  - "This unit is placed in a space area instead of on a planet. This unit can move and retreat as if it were a ship..."
- [ ] **Chaos Mapping (`cm`)** · Faction tech · animation: no animation
  - "Other players cannot activate asteroid fields that contain 1 or more of your ships."
- [ ] **Son of Ragh** · Flagship · animation: no animation
  - No printed ability (`units/pok.json:925`).
- [ ] **Scavenger Zeta** · Mech · animation: no animation
  - "DEPLOY: After you gain control of a planet, you may spend 1 trade good to place 1 mech on that planet."
- [ ] **Gurno Aggero** · Hero · animation: redraw (the dock relay firing, a ring of vitrified rock spreading) · The abstract blast ring had nothing of the Saar in it.
  - "ACTION: Choose 1 system that is adjacent to 1 of your space docks. Destroy all other players' infantry and fighters in that system."
- [ ] **Rowl Sarrig** · Commander · animation: no animation
  - "When you produce fighters or infantry: You may place each of those units at any of your space docks that are not blockaded."
- [ ] **Captain Mendosa** · Agent · animation: no animation
  - "You may exhaust this card to increase the move value of 1 of that player's ships..."
- [ ] **Ragh's Call** · Promissory note · animation: no animation
  - "Remove all of the Saar player's ground forces from that planet and place them on a planet controlled by the Saar player."
- [ ] **Deorbit Barrage (`saarbt`)** · Breakthrough · animation: keep
  - "ACTION: Exhaust this card and spend any amount of resources to choose a planet up to 2 systems away from an asteroid field that contains your ships..."

Asset paths: `assets/data/factions/base.json:672` (faction block).

## Sardakk

- [ ] **Unrelenting** · Ability · animation: no animation
  - "Apply +1 to the result of each of your unit's combat rolls."
- [ ] **Exotrireme II (`exo2`)** · Faction tech · animation: keep · battle
  - "After a round of space combat, you may destroy this unit to destroy up to 2 ships in this system."
- [ ] **Valkyrie Particle Weave (`vpw`)** · Faction tech · animation: no animation
  - "if your opponent produced 1 or more hits, you produce 1 additional hit."
- [ ] **C'morran N'orr** · Flagship · animation: no animation
  - "Apply +1 to the result of each of your other ship's combat rolls in this system."
- [ ] **Valkyrie Exoskeleton** · Mech · animation: no animation
  - "After this unit uses its SUSTAIN DAMAGE ability during ground combat, it produces 1 hit against your opponent's ground forces..."
- [ ] **Sh'val, Harbinger** · Hero · animation: keep
  - "You may skip directly to the 'Commit Ground Forces' step..."
- [ ] **G'hom Sek'kus** · Commander · animation: no animation
  - "You can commit (move) up to 1 ground force from each planet in the active system and each planet in adjacent systems..."
- [ ] **T'ro** · Agent · animation: no animation
  - "that player may place 2 infantry from their reinforcements on a planet they control in the active system."
- [ ] **Tekklar Legion** · Promissory note · animation: no animation
  - "Apply +1 to the result of each of your unit's combat rolls during this combat..."
- [ ] **N'orr Supremacy (`sardakkbt`)** · Breakthrough · animation: no animation
  - "After you win a combat, either gain 1 command token or research a unit upgrade technology."

Asset paths: `assets/data/factions/base.json:737` (faction block).

## Sol

- [ ] **Orbital Drop** · Ability · animation: keep
  - "ACTION: Spend 1 token from your strategy pool to place 2 infantry from your reinforcements on 1 planet you control."
- [ ] **Versatile** · Ability · animation: no animation
  - "When you gain command tokens during the status phase: Gain 1 additional command token."
- [ ] **Spec Ops II (`so2`)** · Faction tech · animation: no animation
  - "After this unit is destroyed, roll 1 die. If the result is 5 or greater, place the unit on this card..."
- [ ] **Advanced Carrier II (`ac2`)** · Faction tech · animation: no animation
  - Unit upgrade: "Cost 3, Combat 9, Move 2, Capacity 8, SUSTAIN DAMAGE."
- [ ] **Genesis** · Flagship · animation: no animation · rejected: automatic and frequent (once per round).
  - "At the end of the status phase, place 1 infantry from your reinforcements in this system's space area."
- [ ] **ZS Thunderbolt M2** · Mech · animation: no animation
  - "DEPLOY: After you use your Orbital Drop faction ability, you may spend 3 resources to place 1 mech on that planet."
- [ ] **Jace X, 4th Air Legion** · Hero · animation: keep
  - "ACTION: Remove each of your command tokens from the game board and return them to your reinforcements."
- [ ] **Claire Gibson** · Commander · animation: no animation
  - "At the start of a ground combat on a planet you control: You may place 1 infantry from your reinforcements on that planet."
- [ ] **Evelyn DeLouis** · Agent · animation: no animation
  - "choose 1 ground force in the active system; that ground force rolls 1 additional die during this combat round."
- [ ] **Military Support** · Promissory note · animation: no animation
  - "you may place 2 infantry from your reinforcements on any planet you control."
- [ ] **Bellum Gloriosum (`solbt`)** · Breakthrough · animation: no animation
  - "you may also produce any combination of ground forces or fighters up to that ship's capacity..."

Asset paths: `assets/data/factions/base.json:801` (faction block).

## Titans

- [ ] **Terragenesis** · Ability · animation: no animation
  - "After you explore a planet that does not have a sleeper token: You may place or move 1 sleeper token onto that planet."
- [ ] **Awaken** · Ability · animation: keep
  - "After you activate a system that contains 1 or more of your sleeper tokens: You may replace each of those tokens with 1 PDS..."
- [ ] **Coalescence** · Ability · animation: no animation
  - "your units must participate in combat during the 'Space Combat' or 'Ground Combat' steps."
- [ ] **Hel-Titan II (`ht2`)** · Faction tech · animation: no animation
  - "This unit is treated as both a structure and a ground force. It cannot be transported."
- [ ] **Saturn Engine II (`se2`)** · Faction tech · animation: no animation
  - Unit upgrade: "Cost 2, Combat 6, Move 3, Capacity 2, SUSTAIN DAMAGE."
- [ ] **Ouranos** · Flagship · animation: no animation
  - "DEPLOY: After you activate a system that contains 1 or more of your PDS, you may replace 1 of those PDS with this unit."
- [ ] **Hecatoncheires** · Mech · animation: no animation
  - "DEPLOY: When you would place a PDS on a planet, you may place 1 mech and 1 infantry on that planet instead."
- [ ] **Ul the Progenitor** · Hero · animation: keep
  - "ACTION: Ready Elysium and attach this card to it. Its resource and influence values are each increased by 3..."
- [ ] **Tungstantus** · Commander · animation: no animation
  - "When 1 or more of your units use PRODUCTION: You may gain 1 trade good."
- [ ] **Tellurian** · Agent · animation: no animation
  - "Before a hit would be assigned: You may exhaust this card to cancel that hit."
- [ ] **Terraform** · Promissory note · animation: no animation
  - "Attach this card to a non-home planet you control other than Mecatol Rex..."
- [ ] **Slumberstate Computing (`titansbt`)** · Breakthrough · animation: no animation
  - "you may choose for your units to coexist instead..."

Asset paths: `assets/data/factions/pok.json:227` (faction block).

## Winnu

- [ ] **Blood Ties** · Ability · animation: no animation
  - "You do not have to spend influence to remove the custodians token from Mecatol Rex."
- [ ] **Reclamation** · Ability · animation: keep
  - "You may place 1 PDS and 1 space dock from your reinforcements on Mecatol Rex."
- [ ] **Lazax Gate Folding (`lgf`)** · Faction tech · animation: no animation
  - "treat its system as if it has both an alpha and beta wormhole."
- [ ] **Hegemonic Trade Policy (`htp`)** · Faction tech · animation: no animation
  - "swap the resource and influence values of 1 planet you control during that use of Production."
- [ ] **Salai Sai Corian** · Flagship · animation: no animation
  - "it rolls a number of dice (hit on a 7) equal to the number of your opponent's non-fighter ships in this system."
- [ ] **Reclaimer** · Mech · animation: no animation
  - "you may place 1 PDS or 1 space dock from your reinforcements on this planet."
- [ ] **Mathis Mathinus** · Hero · animation: keep
  - "ACTION: Perform the primary ability of any strategy card..."
- [ ] **Rickar Rickani** · Commander · animation: no animation
  - "Apply +2 to the result of each of your unit's combat rolls in the Mecatol Rex system, your home system..."
- [ ] **Berekar Berekon** · Agent · animation: no animation
  - "You may exhaust this card to reduce the combined cost of the produced units by 2."
- [ ] **Acquiescence** · Promissory note · animation: no animation
  - "You do not have to spend or place a command token to resolve the secondary ability of that strategy card."
- [ ] **Imperator (`winnubt`)** · Breakthrough · animation: no animation
  - "Apply +1 to the results of each of your unit's combat rolls for each 'Support for the Throne' in your opponent's play area."

Asset paths: `assets/data/factions/base.json:866` (faction block).

## Xxcha

- [ ] **Peace Accords** · Ability · animation: redraw (garden fronds and a shell seal closing over the new planet) · The olive branch was Earth's peace emblem.
  - "You may gain control of 1 planet other than Mecatol Rex that does not contain any units and is in a system that is adjacent to a planet you control."
- [ ] **Quash** · Ability · animation: no animation · engine ready. Not recommended: the agenda window only, needs a new surface there; the weakest of the six.
  - "When an agenda is revealed: You may spend 1 token from your strategy pool to discard that agenda and reveal 1 agenda from the top of the deck."
- [ ] **Instinct Training (`it`)** · Faction tech · animation: no animation
  - "when another player plays an action card; cancel that action card."
- [ ] **Nullification Field (`nf`)** · Faction tech · animation: no animation
  - "immediately end that player's turn."
- [ ] **Loncara Ssodu** · Flagship · animation: no animation
  - "You may use this unit's SPACE CANNON against ships that are in adjacent systems."
- [ ] **Indomitus** · Mech · animation: no animation
  - "You may use this unit's SPACE CANNON against ships that are in adjacent systems."
- [ ] **Xxekir Grom** · Hero · animation: redraw (the dome as a Xxcha shell with growth rings) · The force dome was a generic shield.
  - "When you exhaust planets: combine the values of their resources and influence."
- [ ] **Elder Qanoj** · Commander · animation: no animation
  - "Each planet you exhaust to cast votes provides 1 additional vote."
- [ ] **Ggrocuto Rinn** · Agent · animation: no animation
  - "ACTION: Exhaust this card to ready any planet..."
- [ ] **Political Favor** · Promissory note · animation: no animation
  - "discard the revealed agenda and reveal 1 agenda from the top of the deck."
- [ ] **Archon's Gift (`xxchabt`)** · Breakthrough · animation: no animation
  - "You can spend influence as if it were resources. You can spend resources as if it were influence."

Asset paths: `assets/data/factions/base.json:938` (faction block).

## Yin

- [ ] **Indoctrination** · Ability · animation: done (T-0063) · battle
  - "You may spend 2 influence to replace 1 of your opponent's participating infantry with 1 infantry from your reinforcements."
- [ ] **Devotion** · Ability · animation: no animation · engine ready, recommended. Battle. Idea: the Yin ship flares violet and collapses, one beam to the enemy (quiet, the T-0063 measure).
  - "You may destroy 1 of your cruisers or destroyers in the active system to produce 1 hit and assign it to 1 of your opponent's ships..."
- [ ] **Yin Spinner (`yso`)** · Faction tech · animation: no animation
  - "place up to 2 infantry from your reinforcements on any planet you control or in any space area..."
- [ ] **Impulse Core (`ic`)** · Faction tech · animation: no animation
  - "you may destroy 1 of your cruisers or destroyers in the active system to produce 1 hit against your opponent's ships..."
- [ ] **Van Hauge** · Flagship · animation: no animation · engine ready. Battle. Idea: a violet implosion, the destroyed ships dissolve. Optional: same ship-death beat as Devotion.
  - "When this ship is destroyed, destroy all ships in this system."
- [ ] **Moyin's Ashes** · Mech · animation: no animation · Indoctrination's animation already covers the egg opening on the mech.
  - "DEPLOY: When you use your Indoctrination faction ability, you may spend 1 additional influence to replace your opponent's unit with 1 mech..."
- [ ] **Dannel of the Tenth** · Hero · animation: done (T-0063)
  - "ACTION: Commit up to 3 infantry from your reinforcements to any non-home planets..."
- [ ] **Brother Omar** · Commander · animation: no animation
  - "This card satisfies a green technology prerequisite..."
- [ ] **Brother Milor** · Agent · animation: no animation
  - "You may exhaust this card to allow that player to place 2 fighters in the destroyed unit's system..."
- [ ] **Greyfire Mutagen** · Promissory note · animation: no animation
  - "Replace 1 of your opponent's infantry with 1 infantry from your reinforcements."
- [ ] **Yin Ascendant (`yinbt`)** · Breakthrough · animation: no animation
  - "gain the alliance ability of a random, unused faction."

Asset paths: `assets/data/factions/base.json:1004` (faction block).

## Yssaril

- [ ] **Stall Tactics** · Ability · animation: no animation
  - "ACTION: Discard 1 action card from your hand."
- [ ] **Scheming** · Ability · animation: no animation
  - "When you draw 1 or more action cards: Draw 1 additional action card. Then, choose and discard 1 action card from your hand."
- [ ] **Crafty** · Ability · animation: no animation
  - "You can have any number of action cards in your hand..."
- [ ] **Transparasteel Plating (`tp`)** · Faction tech · animation: no animation
  - "During your turn of the action phase, players that have passed cannot play action cards."
- [ ] **Mageon Implants (`mi`)** · Faction tech · animation: redraw (cards sliding out of the rival's shadow, one peeling away) · The shadow claw was a generic thief.
  - "ACTION: Exhaust this card to look at another player's hand of action cards. Choose 1 of those cards and add it to your hand."
- [ ] **Y'sia Y'ssrila** · Flagship · animation: no animation
  - "This ship can move through systems that contain other player's ships."
- [ ] **Blackshade Infiltrator** · Mech · animation: no animation · recommended. Map. Idea: the mech rises out of jungle shadow on the planet.
  - "DEPLOY: After you use your Stall Tactics faction ability, you may place 1 mech on a planet you control."
- [ ] **Kyver, Blade and Key** · Hero · animation: keep
  - "Each other player shows you 1 action card from their hand..."
- [ ] **So Ata** · Commander · animation: no animation
  - "You may look at that player's action cards, promissory notes, or secret objectives."
- [ ] **Ssruu** · Agent · animation: no animation
  - "This card has the text ability of each other player's agent, even if that agent is exhausted."
- [ ] **Spy Net** · Promissory note · animation: no animation
  - "Look at the Yssaril player's hand of action cards. Choose 1 of those cards and add it to your hand."
- [ ] **Deepgloom Executable (`yssarilbt`)** · Breakthrough · animation: no animation
  - "You can allow other players to use your STALL TACTICS or SCHEMING faction abilities..."

Asset paths: `assets/data/factions/base.json:1067` (faction block).

## Relic

Not a faction: one animation that belongs to any player who draws the relic. Its own list so that the
count stays honest.

- [ ] **Stellar Converter** · Relic · animation: keep · The only factionless animation.
  - "destroy a planet and place the destroyed-planet token" (`assets/data/relics/pok.json:35`)

Asset paths: `assets/data/relics/pok.json:35`.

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
