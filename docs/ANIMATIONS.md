# Animations — faction signatures and the app audit

What lives here:

1. **Faction signatures** (section 1) — one defining moment per faction, as agreed with the user on
   2026-12-01. The mechanism and its rules are in `docs/rules/R64.md` §64.5; the recipes are code in
   `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts`.
2. **App-wide animation audit** (section 2) — every animated surface from the menu to the victory
   screen, waiting for the user's OK / ugly / missing marks. It does not block the faction blocks.
3. **Foundation** already in place (section 3) and **handoff** for a new session (section 4) — read
   the handoff first, it says what is done, how to add one faction and what comes next.

## How a signature is built

- The engine writes a public `ability_used` note whenever a component resolves; the note may name the
  system (`position`). Hidden information never triggers a signature.
- **Tier A** = board effect with a light dim/sweep (1.8–3 s). **Tier B** = micro mark (≤ 1.2 s, no dim,
  never blocks: no Skip, no Escape, the queue moves on at once). Anything that can fire most rounds is
  B; ACTION and rare components are A. Setting "Faction animations" (Full / Short / Off) plays A as B
  under *Short*; heroes keep their scenes.
- Only existing building blocks: the hero recipe type (`HeroFxRecipe`: dim, sweep, quake, flash, tone),
  unit sprites, `battleSound` samples, CSS/SVG marks. No new image or sound assets (user decision).
- Blocks F1–F5 below are implemented one per commit; each adds its rows to R64 §64.5 and its entries to
  `SIGNATURE_FX`, plus one `*FxMarks.tsx` component when the mark is new.

## 1. Faction signatures

| Faction | Core identity | Primary signature (component · tier) | Animation idea | Secondary (tier) | Trigger | Block |
|---|---|---|---|---|---|---|
| **muaat** | forge-smiths inside living stars | **Star Forge** (ability, ACTION) · A | The war sun's core swells white-hot, a molten ring spins out, then 2 fighters / 1 destroyer are "poured" out of the sun along ember trails; heat-haze ripple over the tile. The Inferno flagship (place 1 cruiser) = same recipe, smaller. | Magmus Reactor: supernova flares when it produces (B); ships entering a supernova glow orange (B, flight) | ACTION | F1a |
| **sol** | disciplined human military | **Orbital Drop** (ability, ACTION) · A | Two pods streak down from the top edge with retro-thruster flares, punch into the planet, dust ring, infantry chevrons pop up. Mech deploy (ZS Thunderbolt) = a third, heavier pod. Must look different from the Yin hero "drop" mark (pods, not clones). | Genesis flagship: infantry blinks into the space area at status phase (B) | ACTION | F1a |
| **l1z1x** | machine mindnet that converts what it conquers | **Assimilate** (ability) · A | On the captured planet the rival PDS / space dock gets crawling red circuit lines, glitches (static slices), then flips to L1Z1X colour with a scan-line sweep. | Harrow: ships fire bombardment down into the ground combat each round (B, invasion overlay) | ability note | F1a |
| **titans** | sleeping giants under planets | **Awaken** (ability) · A | Sleeper rune on the planet cracks, the ground heaves (small quake), a Hel-Titan PDS rises out of a fissure with pink magma light. | Terragenesis: a dormant rune is etched into the planet (B); Ouranos replacing a PDS (A, bigger rise) | ability note | F1b |
| **mahact** | gene-sorcerers who steal will | **Edict** (ability: take a rival command token after winning combat) · A | A crimson gene-helix whips from the combat system to the loser's command sheet, rips one token out and drags it into the Mahact fleet pool. | Starlancer mech ends a rival's turn: chain links lock the activated system (A); Imperia commander use: faint crown glyph (B) | ability note | F1b |
| **yin** | zealot clone brotherhood | **Indoctrination** (ability, ground combat) · A | In the ground combat the chosen enemy infantry is bathed in a white halo, its colour bleeds to Yin, a soft choral hum. Moyin's Ashes variant = halo turns into a mech. | Devotion: a cruiser/destroyer sacrifices itself, white lance to the target (B); Van Hauge destroyed → white implosion wipes the system (A, rare) | ability note | F1b |
| **mentak** | pirates and raiders | **Ambush** (ability, start of space combat) · A in battle | Cruisers/destroyers decloak from an asteroid-shadow shimmer at the screen edge and fire first. | Pillage: a grappling hook snatches a coin from the victim's panel to Mentak's (B, HUD); Salvage Operations: wreck re-floated as a Mentak ship (B) | ability note | F2a |
| **letnev** | heavy armoured baronial navy | **Munitions Reserves** (spend 2 TG, re-roll) · B in battle | Shell casings eject, the chosen dice are reloaded with a mechanical clack and re-thrown. | Arc Secundus: welding-spark repair at each round start (B); its arrival shatters planetary shields in the system (B) | ability note | F2a |
| **sardakk** | relentless insectoid warriors | **Exotrireme II** (sacrifice after a combat round, destroy up to 2 ships) · A in battle | The Exotrireme rams: claw-slash streak, both targets crumple, heavy quake. | Valkyrie Exoskeleton: after sustaining, a counter-claw hits a ground force (B); Unrelenting stays passive (no FX) | ability note | F2a |
| **jolnar** | arrogant genius scientists | **J.N.S. Hylarim** (9–10 → 2 extra hits) · B in battle | A natural 9/10 die flashes blue, splits into a triple lance. | E-Res Siphons: a blue data stream from the activated system to the Jol-Nar home with "+4" (B); Brilliant/Analytical research: holo-lattice ring on the tech (B) | ability note | F2a |
| **nekro** | virus that steals technology | **Technological Singularity** (gain tech when an opponent's unit dies) · B in battle | The destroyed unit dissolves into a red data stream that flows to the Nekro panel; the tech chip glitches in. | Valefar Assimilator X/Y: an X/Y glyph is branded onto the victim's faction tech (A-short); Propagation: glitchy "+3 CC" (B) | ability note | F2b |
| **cabal** | ravenous rift devourers | **Devour** (capture destroyed units) · B in battle | Destroyed enemy units are pulled into a red maw instead of exploding, shrink and vanish towards the Cabal sheet. | Vortex (ACTION, capture an adjacent unit): a tendril reaches from the dock system and snatches it (A); Dimensional Tear: permanent slow rift swirl under the dock (ambient) | ability note | F2b |
| **nomad** | wandering station, many agents | **The Thundarian** (agent: rewind the combat round) · A in battle | Time-ripple over the combat, dice fly back up into the hands, the round counter spins back. | Field Marshal Mercer relocates ground forces (B); Memoria flagship adjacency link to its mechs (hover-only) | ability note | F2b |
| **argent** | flocking wing navy | **Raid Formation** (excess AFB hits damage sustain ships) · B in battle | AFB salvo streaks in a V-formation strafing run; spill-over hits crack the sustain ships' armour. | Strike Wing Alpha flights: V-formation trails on the map (B, flight) | ability note | F2b |
| **ghost (Creuss)** | beings of the wormholes | **Dimensional Splicer** (tech: 1 hit at combat start) · B in battle | A wormhole tear opens over the battle field and spits a hit into the enemy fleet. The planned primary — ships fading into a wormhole and re-emerging — is already the generic flight for every faction (`jump` legs + `wormholeIn`/`wormholeOut` swirls), so it needed no new work; Quantum Entanglement / Slipstream stay passive modifiers. | Existing: token portals, Hil Colish delta, hero rift | ability note | F3b |
| **naalu** | telepaths who see you coming | **Foresight** (ships slip away when a rival moves in) · A | Violet after-images: the Naalu ships blink out and reappear in the adjacent system, a strategy token clicks into place there. | Telepathic: a psionic ripple across the strategy-card bar as the "0" token lands (B, once per round); Neuroglaive: violet spike over the activated system, fleet token drops (B) | ability note | F3a |
| **yssaril** | spies and thieves | **Y'sia Y'ssrila** flagship (moves through rival ships) · B in flight | The flagship goes chameleon-translucent while passing occupied systems. Done in F3c as a flight effect: any ship passing through a system with rival ships (only legal with a pass-through permit) slips through translucent (`FlightLeg.cloak`). | Mageon Implants: a shadow claw dips into the victim's hand chip and pulls out a face-down card (B, nothing revealed); Stall Tactics: a slit-eye blink on the Yssaril panel (B) | ability note | F3c |
| **saar** | homeless scavenger clan | **Deorbit Barrage** (breakthrough, ACTION) · A | Asteroid chunks break off the asteroid field, arc across and rain onto the target planet (dust, quake). | Floating Factory: heavy flight with smoke and debris trails (B, flight); Scavenge: scrap claw +1 TG on planet gain (B) | ACTION | F3b |
| **arborec** | fungal hive symphony | **Mitosis** (ability, status phase) · B | A spore puff over the chosen planet, a vine curls up and an infantry sprouts. Letani Behemoth deploy = bigger bloom. | Duha Menaimon production: spore cloud over the system (B); Letani Warrior II regrowth from the card (B) | ability note | F3a |
| **winnu** | heirs of the Lazax throne | **Reclamation** (PDS + dock on Mecatol) · A | Golden imperial sigil stamps Mecatol, structures rise under a crown halo. | Lazax Gate Folding: α/β wormhole glyphs flicker over Mecatol (B); Blood Ties: the Custodians moment gets a Winnu-gold tint (B) | ability note | F3a |
| **hacan** | merchant emirate | **Trade caravan** (any transaction — Guild Ships, Arbiters) · B | A golden caravan arc runs between the two players' home systems with coins along it (reuse the `caravan` keyframe from the hero FX). | Production Biomes (ACTION, +4 TG): coin fountain over the Hacan home (A); Wrath of Kenara: a coin flicks onto the die (+1) in battle (B) | `promissory_traded` / ACTION | F4 |
| **xxcha** | diplomats and turtles | **Peace Accords** (annex a planet after Diplomacy) · A | Olive-green diplomatic seal blooms over the planet, the control token settles in softly. | Quash: the agenda card is stamped and slides away in the agenda overlay (B); Instinct Training: a shell shield blocks the played action card (B); flagship/mech SPACE CANNON at adjacent systems: long arc shot (B) | ability note | F4 |
| **keleres (m/x/a)** | Mecatol's secret police council | **Artemiris toll** (activating its system costs 2 influence) · B | A Tribunii seal flashes on the activated system and two influence chips fly to the Keleres panel. | Law's Order: laws dim with a gavel tap for the turn (B); Omniopiares toll on ground commit (B) | `laws_blanked` / ability note | F4 |
| **firmament** | hidden conspirators | **Plot placed** (Plots / Black Ops) · B | A face-down plot card slides into the play area under a shadow, a rival's control token is pinned onto it. | Heaven's Eye repair (B). Existing: Sharsiss coil hero, Blade's Orchestra flip | `plot_placed` / `plot_token` | F4 |
| **obsidian** | the revealed blade | **Neural Parasite (O)** (kills 1 rival infantry each turn) · B | A violet needle drops onto the infantry, it withers. | Planesplitter (O) moves an ingress token (B). Existing: Orchestra, Seethe, Eternity hero | ability note | F5 |
| **empyrean** | silent watchers of the void | existing Void Tether (A) | — | Watcher mech cancels an action card: eye closes, card shatters (B); Aetherpassage: violet corridor through their ships (B) | ability note | F5 |
| **bastion** | last stand, galvanized defenders | existing Galvanize, The Icon | — | Liberate: rally flag on the planet, it readies / an infantry drops (B) | ability note | F5 |
| **deepwrought** | ocean scholars | existing Tide, Dive | — | Visionaria Select: research beams to each paying player (B) | ability note | F5 |
| **crimson** | broken-dimension rebels | existing breaches, mirror swap, Sundered, Sever | — | Subatomic Splicer: a ship re-forms at the home dock (B) | ability note | F5 |
| **ralnel** | paranoid corporate consortium | existing Survival Instinct, Miniaturization, Last Dispatch | — | Nanomachines repair: nano-sparks on damaged units (B) | ability note | F5 |
| **naaz** | mech-loving archaeologist alliance | **Eidolon flip** (mech becomes a ship in space combat) · B in battle | The mech folds into its Z-Grav space form with a mechanical unfold and thruster ignition. | Fabrication (ACTION): two relic fragments fuse in a forge glow before the relic reveal (A) | ability note / ACTION | F5 |

Order of blocks: **F1a** Muaat, Sol, L1Z1X · **F1b** Titans, Mahact, Yin · **F2a** Mentak, Letnev,
Sardakk, Jol-Nar · **F2b** Nekro, Cabal, Nomad, Argent (all eight combat signatures are drawn inside
the battle window) · **F3a** Naalu, Arborec, Winnu (map notes) · **F3b** Creuss, Saar
(Splicer in battle, Deorbit on the map) · **F3c** Yssaril (per-unit flight opacity) ·
**F4** economy/politics (Hacan, Xxcha, Keleres, Firmament) ·
**F5** extras for factions that already have board effects (Obsidian, Empyrean, Bastion, Deepwrought,
Crimson, Ral Nel, Naaz). Existing generic
moments (not faction): The Fracture, breakthrough, Custodians removed, Stellar Converter, phase/round
sweep, "Your turn"; all 33 heroes already have a board recipe.

**Status**: F1a and F1b done - `abilities:star_forge`, `abilities:orbital_drop`,
`abilities:assimilate`, `abilities:awaken`, `abilities:edict`, `abilities:indoctrination`; F2 done -
`abilities:ambush`, `abilities:munitions`, `technologies:exo2`, `units:jolnar_flagship`,
`abilities:technological_singularity`, `abilities:devour`, `leaders:nomadagentthundarian`,
`abilities:raid_formation`; F3a done - `abilities:foresight`, `abilities:mitosis`,
`abilities:reclamation`; F3b done - `breakthroughs:saarbt`, `technologies:ds`; S1 + F4/F5 done - one
shared visual language for every glyph, and `technologies:pm` (Hacan), `abilities:peace_accords`
(Xxcha), `units:keleres_flagship` (Keleres), `abilities:plotsplots` (Firmament),
`technologies:parasite-obs` (Obsidian), `units:empyrean_mech` (Empyrean), `abilities:liberate`
(Bastion), `breakthroughs:deepwroughtbt` (Deepwrought), `technologies:subatomic` (Crimson),
`technologies:nanomachines` (Ral Nel), `units:naaz_mech` (Naaz, battle window) and
`technologies:mi` (Yssaril: Mageon Implants, the plan's secondary); F3c done - Yssaril's
flagship translucency in flight (`FlightLeg.cloak`, R64 §64.5 "Flight, not a note") - see
`PROGRESS.md`. Every faction now has a signature. Still open: the plan's remaining secondaries.
Hero timing (R64 §64.4): new decision windows wait for a blocking moment to end; the Arborec hero
plays after its production (`HeroFxRecipe.after`).

## 2. App-wide animation audit

Pre-filled with what exists in code; the user marks each row OK / ugly / missing and adds rows.
Rows marked "?" need a look before deciding.

| Area | Where (files) | What exists | Status | Notes |
|---|---|---|---|---|
| Start screen / boot | `pages/StartScreen.module.css` | warp bloom, warp ring, menu rise, boot pulse, progress slide | | |
| Main menu | `pages/MainMenu.module.css` | rise, fade-in | | |
| Lobby / settings / header menu | `tabs/HeaderMenu`, `settings/` | ? | | |
| Setup: players / seats | `setup/steps/Step_Players`, `SeatBoard` | stage-in, card-in, start/owner pulse, ring pulse | | |
| Setup: faction pick | `setup/steps/Step_Faction`, `FactionBackdrop`, `FactionSummary`, `GlyphText` | portrait glow/unblur/idle, glitch, scan band, lore-in, glyph text | | |
| Game intro | `setup/GameIntro` | title, crawl, cards, begin | | |
| Map loading | `MapSurveyLoader`, `MapViewportLoader` | survey sweep/core/bloom | | |
| Phase / turn transitions | `KeyMoments/PhaseSweep`, `PhaseNoticePanel`, `GameStatePanel` | sweep bar, phase pulse, slide-down | | |
| Strategy card pick | `shared/ui/StrategyCardPicker` | fade, header-in, card-in, next-phase pulse | | |
| Turn controls / end turn | `TurnControls`, `TurnStatusChip`, `ChessClockPanel` | activate pulse, end-turn nudge, card deal, beacon, clock blink | | |
| Tactical action window | `TacticalActionWindow`, `MapTile` | window rise, move source/range/drop pulses | | |
| Ship flight / unit add-remove | `UnitStack`, `FlightEngines`, `MapUnitTransitionLayer`, `MoveRouteLayer` | flight burn, engines, unit appear/removed/added, count change | | |
| Command token placed / activation | `CommandCounterLayer` | ? | | |
| Planet control change | `ControlTokensLayer`, `PlanetOwnerBadge` | ? | | |
| Space combat | `battle/BattleOverlay` (81 keyframes), `BattleAmbience`, `useBattleFx` | beams, missiles, shields, sustain, retreat, explosions, victor | | |
| Space cannon / AFB / bombardment | `SpaceCannonStepPanel`, `BattleOverlay` | beam shot, die pop, AC charge/beam/impact | | |
| Ground combat / invasion | `battle/GroundCombat`, `invasion/InvasionOverlay` | drop, dust, shells, mech blast | | |
| Dice | `dice/` 3D stage, `DiceTray`, `TableRoll` | physical d10, toast | | |
| Production | `production/ProductionOverlay` | prod-in | | |
| Technology research | `technology/TechnologyOverlay` | tech-in, can-research pulse | | |
| Exploration | `exploration/ExplorationOverlay` | exp-in, card-in | | |
| Relic reveal | `relics/RelicReveal` | converge, tear, flash, materialize, flip, shine | | |
| Action card play (drag from hand) | `BottomHandDock`, `SecretHand` | hand dock has NO keyframes (a test asserts it) | | |
| Promissory note given / played | `PromissoryNote` chip | ? | | |
| Objectives / scoring VP | `objectives/ObjectiveTable`, `PlayerDeck` gauge | gauge rise, ? on scoring | | |
| Agenda / voting | `agenda/AgendaOverlay` | council-in, seat-in | | |
| Laws in play | `objectives/LawsInPlay/LawCard` | ? | | |
| Leaders (agent/commander unlock) | `player/components/Leader` | ? | | |
| Hero use | `KeyMomentStage` + `HeroBoardFxLayer` + `*FxMarks` | portrait scene + board recipe | | |
| Thunder's Edge / Fracture | `thunders-edge/`, `KeyMomentStage` | die roll, fracture scene | | |
| Chat / faction voice | `chat/ChatPanel`, `FactionVoice` | pulse, bubble-in | | |
| Chronicle | `chronicle/` | page turn, alarm, ping, write | | |
| Tutorial | `tutorial/` | spotlight pulse, tip-in | | |
| Elimination / speaker change | ? | ? | | |
| Victory | `victory/VictoryScreen`, `Podium`, `AchievementCard` | stage, portrait, crawl, podium rise, card-in | | |

## 3. Foundation already in place (block A1, commit `baad2d83`)

- One motion scale (`ds/tokens.css`: `--ds-dur-enter/exit/emphasis`, `--ds-ease-out`; reduced motion
  zeroes them) and one place that answers "may this play?" (`shared/motion/motionPolicy.ts`:
  `prefersReducedMotion()`, `useReducedMotion()`, `useMotionPolicy()`).
- Setting "Faction animations" (`settings.factionFx`, Settings → Display).
- Guard `styles/reducedMotion.test.ts`: every stylesheet with `@keyframes` handles reduced motion or is
  allow-listed with a reason.

## 4. Handoff — start here in a new session

**State (2026-12-01).** Blocks A1, F0, F1a, F1b, F2a, F2b, F3a, F3b, S1 + F4/F5 and F3c are in `main`:

| Commit | Block | What it added |
|---|---|---|
| `baad2d83` | A1 | one motion scale (`ds/tokens.css`), `useMotionPolicy`/`prefersReducedMotion` (`shared/motion/`), setting `factionFx` (Settings → Display → Animations), guard `styles/reducedMotion.test.ts` |
| `8a29b2d2` | F0 | `MOMENT_HANDLERS` table in `KeyMoments/keyMoments.ts`, `SIGNATURE_FX` registry (`KeyMoments/signatureFx.ts`), optional `position` on `ability_used` notes, RULES.md 64.5, guard `tests/test_signature_fx_guard.py` |
| `7ef2295a` | F1a | `abilities:star_forge`, `abilities:orbital_drop`, `abilities:assimilate` |
| `e46cb00f` | F1b | `abilities:awaken`, `abilities:edict`, `abilities:indoctrination` |
| `873d431b` | F2a | in-battle layer (`battle/BattleSignatureFx` + `battleSignatureStore.ts`, mounted in `BattleOverlay`), `abilities:ambush`, `abilities:munitions`, `technologies:exo2`, `units:jolnar_flagship` |
| `a40b0b95` | F2b | four more battle marks (`singularity`, `devourmaw`, `rewind`, `raid`), `abilities:technological_singularity`, `abilities:devour`, `leaders:nomadagentthundarian`, `abilities:raid_formation` |
| `ca4156b2` | F3a | map marks `foresight`, `mitosis`, `reclamation` (`HeroFxMarks`), `abilities:foresight`, `abilities:mitosis`, `abilities:reclamation` |
| `c2a51916` | F3b | `breakthroughs:saarbt` (map mark `deorbit`), `technologies:ds` (battle mark `splicer`) |
| `783ea6d5` | S1 + F4/F5 | `shared/ui/SignatureMarks` (one glyph module for map and battle), 12 more factions |
| _(see `git log`)_ | F3c | Yssaril flagship translucency in flight (`FlightLeg.cloak`); hero timing: windows wait for the scene (`diceGate` `scene`), Arborec hero after its production (`HeroFxRecipe.after`) |

All 33 factions have a signature; the rest of the game already had its own animations and did not
change. Every block that touches the backend needs a **server restart** (state lives in memory).

**Read first**, in this order: `AGENTS.md`, this file (section 1 = the plan), `docs/rules/R64.md`
§64.5 (the contract), then `KeyMoments/signatureFx.ts` and `KeyMoments/keyMoments.ts`.

**Recipe for ONE faction** — do not skip a step:

1. **Engine note with the system.** The animation starts from a public `ability_used` note:
   `ability_notes.note(state, player, "<component key>", detail, position=<system>)`. Trigger hooks
   registered with `covers=` get the position automatically (`triggers._run_visible` →
   `_note_position`: `ctx["position"]`, else the system of `ctx["planet"]`). ACTION effects and
   accepted offers do NOT write a note, so they add their own — see `titans.awaken`,
   `muaat.resolve_star_forge`, `sol.orbital_drop`.
2. **Row in RULES.md 64.5**: component id, faction, tier, one-line effect.
3. **Entry in `SIGNATURE_FX`**: `tier` + a recipe (`dim`/`sweep` only for tier A). Tier B is
   ≤ 1200 ms, no dim, never blocks (the stage strips those anyway); use it for anything that can fire
   most rounds. Two surfaces: a map recipe (`HeroFxRecipe`: `target`, `mark`, `area`...) and — since
   F2 — a battle recipe (`BattleFxRecipe`: `battle: { anchor }`, `mark` from `BATTLE_MARKS`), drawn by
   `battle/BattleSignatureFx` over the battle field. `isBattleRecipe()` decides the routing.
4. **Draw the glyph** — ONE place for both surfaces: a component in
   `shared/ui/SignatureMarks/SignatureMarks.tsx` (+ its `GLYPHS` entry), built only from the shared
   grammar in `SignatureMarks.module.css`: looks (`stroke`, `strokeHot`, `fillTone`, `body`, `halo`,
   ...) x motions (`pop`, `ring`, `draw`, `fall`, `depart`, ...) timed with `t(atBeat, lenBeats)` on
   the 12-beat clock, the shared `Frame` (charge halo + impact ring) and the shared silhouettes. No
   new colours (only `--tone`), no fixed milliseconds. Then: map glyph -> name in `FxMark`
   (`heroBoardFx.ts`) and `glyph("name")` in the `DRAW` table of `layers/HeroFxMarks.tsx`; battle
   glyph -> name in `BATTLE_MARKS` (`battle/battleSignatureStore.ts`), drawn facing +x (the layer
   mirrors it). `SignatureMarks.test.tsx` checks every glyph is on the clock.
5. **Test**: the faction flow test asserts the note names the system (`tests/factions/test_flows_*`);
   `signatureFx.test.ts` (tier, duration, micro rules, surface) and `test_signature_fx_guard.py`
   (table ↔ registry) cover the rest; `BattleSignatureFx.test.tsx` renders every battle mark.
6. **QA + docs + commit** (below).

**Hard rules learned in F1/F2:**

- Do **not** route accepted offers through `_run_visible` in `triggers.py`. It looks tempting (those
  offers leave no note), but it changes a core trigger path inside a presentation block and can
  duplicate notes of hooks that write their own. An effect that needs a note writes one itself
  (`munitions_reroll`, `exotrireme`) or a central point notes generically (`battle.natural_extra_hits`
  calls `ability_notes.note_point`, so no component id is hardcoded in the engine).
- No new image or sound assets (user decision): only `HeroFxRecipe`, unit sprites, `battleSound`
  samples and CSS/SVG drawings.
- Hidden information never triggers a signature (RULES.md 64.1). A note may say "took a card", never
  which card.
- A board effect must be checked on a rotated board (`rotateBoardToSeat`): positions come from tiles.
- A battle signature never anchors to a tile: `BattleOverlay` is opaque and covers the map, so the
  mark goes to a fleet panel (`self`/`foe`) or the middle (`center`).
- One block = code + tests + a `docs/PROGRESS.md` section + commit. Specific files only, no
  `git add .`, no push.

**QA**

```bash
uv run ruff check <changed> && uv run mypy <changed>
uv run pytest -q -n auto --ignore=tests/engine        # ~110 s, 6045 passed at S1 + F4/F5
cd frontend && npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed>
npx vitest --run                                      # ~40 s, 1086 passed at S1 + F4/F5
```

**Next blocks** (details in section 1): ~~F3c~~ done (see the F3c section of `PROGRESS.md`; a
live visual check is still owed). **Secondaries** from section 1 (Pillage, Arc Secundus, Telepathic,
Duha Menaimon, Quash, Hacan caravan on transactions...) - each one glyph + one recipe in the shared
module. **A2/A3** gaps and ugly animations — blocked until the audit table in this file gets the
user's marks.

**Open decisions**

1. ~~F2: raise the signature layer above the battle overlay or render inside it?~~ **Decided
   (2026-12-01): inside the battle window** — `BattleSignatureFx` inside `BattleOverlay`'s `.field`,
   anchored to the fleet panels. Implemented in F2a; F2b reuses it.
2. Repeated abilities (Ambush, Munitions, Raid Formation, Mitosis, Pillage…): **decided** — keep the
   plan's tiers (Ambush A, Munitions/Raid Formation B).
3. Manual look in a real game is still owed for all 33 signatures (after the S1 restyle).
4. Section 2 (app-wide audit) still needs the user's OK / ugly / missing marks.
