# Animations - faction signatures and the app audit

- **Contract** (sources, tiers, setting, queue, the list of what exists): `docs/rules/R64.md` 64.4-64.5.
- **Code**: recipes in `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts`, glyphs in
  `frontend/src/shared/ui/SignatureMarks`.
- **Original plan** with every idea described: `docs/archive/ANIMATIONS_PLAN_2026-12-01.md`.

**Status (2026-12-02):** every faction has a signature. Open: the extra ideas (section 1), the user's
marks in the app audit (section 2) and a manual look at all signatures in a real game.

**Motif rule (user, 2026-12-04):** draw what the lore and the card say, never a pun on the name or a generic symbol (the Yin hero showed a yin-yang sign; the Yin are cloned monks).
Sources in this order: card text in `assets/`, `frontend/src/entities/lore/`, the art of the card, then the internet (wiki, official art). Name the source in the recipe comment.
Facts per animation: `docs/ANIMATIONS_LORE.md`.

**Scope rule (user, 2026-12-07):** mechs and flagships never get special animations (too many). The only flagship
animation is its shared death (T-0175). Readying Cronos/Tallin Hollow in The Blade's Orchestra is not drawn.
Exception (user, 2026-12-07, later): the two live mech/flagship ability animations already queued for a redraw,
Empyrean Watcher (T-0135) and J.N.S. Hylarim (T-0136), are unfrozen and redrawn; no other mech or flagship gets one.
The non-unit redraws Peace Accords, Mageon Implants (T-0134), Sever (T-0135) and Munitions Reserves (T-0136) are
unfrozen too; the other non-unit animations stay frozen.

**Tone rule (user, 2026-12-07):** "the animations are getting too 'mobile' - too fast or too over the top ... I do
not want the game to be candy; this is Twilight Imperium." Most of the existing work is fine; the direction for all
new and reworked animations is:
- **Weight over speed.** Big hardware moves slowly and heavily; no snappy, bouncy or elastic easing, no overshoot
  "pop" on arrival. Prefer the longer end of any timing range; a hit lands with weight, not with a flash burst.
- **Restraint.** One clear idea per effect. No confetti-like particle sprays, no stacked glows and rainbow
  gradients, no screen-wide flashes for ordinary events. Light is a single tone from the faction palette, dimmer
  than the sprite it belongs to.
- **Grounded, militaristic, sci-fi wargame.** Smoke, heat, metal, beams and shadow - not sparkles, hearts, stars,
  bubbly UI pulses or cartoon squash-and-stretch.
- **Loops stay quiet.** Idle auras and sways are slow (several seconds per cycle) and low amplitude; nothing on
  the board blinks or pulses for attention.
- Every designer ticket states in `## Result` how it follows this rule, and the orchestrator checks it on the
  stills before acceptance. User complaints about specific animations live in `docs/ANIMATIONS_FEEDBACK.md`.

## 1. Open ideas per faction

Tier A = board effect with a light dim, 2.8 s. Tier B = micro mark, at most 1.2 s, never blocks; anything
that can fire most rounds is B. Each idea = one glyph + one recipe (section 3). The finished signatures
are listed in R64 64.5. Creuss, Bastion, Deepwrought, Crimson and Ral Nel have no open ideas.

| Faction | Open ideas (tier) |
|---|---|
| muaat | Magmus Reactor: the supernova flares on production (B); ships entering a supernova glow (B, flight) |
| sol | Genesis: infantry blinks into the space area in the status phase (B) |
| l1z1x | Harrow: ships fire down into the ground combat each round (B, invasion window) |
| titans | Terragenesis: a dormant rune on the planet (B); Ouranos replaces a PDS (A) |
| mahact | Starlancer ends a rival's turn: chains lock the system (A); Imperia: a faint crown (B) |
| yin | Devotion: a white lance to the target (B); Van Hauge destroyed: a white implosion (A) |
| mentak | Pillage: a hook takes a coin from the victim's panel (B); Salvage Operations (B) |
| letnev | Arc Secundus: welding sparks each round (B); its arrival breaks planetary shields (B) |
| sardakk | Valkyrie Exoskeleton: a counter-claw after a sustain (B) |
| jolnar | E-Res Siphons: a data stream home with "+4" (B); Brilliant / Analytical: a ring on the tech (B) |
| nekro | Valefar Assimilator: an X/Y glyph on the victim's tech (A, short); Propagation: "+3" tokens (B) |
| cabal | Vortex: a tendril takes the adjacent unit (A); Dimensional Tear: a slow rift under the dock (ambient) |
| nomad | Field Marshal Mercer moves ground forces (B); Memoria link to its mechs (hover only) |
| argent | Strike Wing Alpha: V-formation trails (B, flight) |
| naalu | Telepathic: a ripple over the strategy cards (B); Neuroglaive: a violet spike (B) |
| yssaril | Stall Tactics: a slit-eye blink on the panel (B) |
| saar | Floating Factory: smoke and debris (B, flight); Scavenge: a scrap claw with +1 TG (B) |
| arborec | Duha Menaimon: a spore cloud (B); Letani Warrior II regrowth (B) |
| winnu | Lazax Gate Folding: wormhole glyphs over Mecatol (B); Blood Ties: gold tint on Custodians (B) |
| hacan | Trade caravan between the two homes on a transaction (B); Wrath of Kenara: a coin on the die (B) |
| xxcha | Quash: the agenda is stamped and slides away (B); Instinct Training: a shell shield (B); long SPACE CANNON arc (B) |
| keleres | Law's Order: the laws dim with a gavel tap (B); Omniopiares toll (B) |
| firmament | Heaven's Eye repair (B) |
| obsidian | Planesplitter moves an ingress token (B) |
| empyrean | Aetherpassage: a violet corridor through their ships (B) |
| naaz | Fabrication: two fragments fuse before the relic reveal (A) |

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
| Space combat | `battle/BattleOverlay`, `BattleAmbience`, `useBattleFx`; flight (T-0904, `docs/plans/battle-flight.md`): `flightBody` (mass, thrust), `patrols`, `manoeuvres`, `fighterPath`, `fleetEntry`, laid by `flightDirector`; war sun: `warSunEntry`, `WarSunArrival`, `wormholeArt` | beams, missiles, shields, sustain, explosions; ships are bodies with mass: thrust, coast, counter-thrust, flames only from the thrusters that fire, 2D turns; entrance ship by ship, war sun through a wormhole on the clock of its sound; between the volleys capital ships hold station and fighters change place one by one; attack runs behind the centre column, recoil, hits that push and turn; drifting wrecks, turn and burn on retreat, victory advance | | |
| Space cannon / AFB / bombardment | `SpaceCannonStepPanel`, `BattleOverlay` | beam shot, die pop, AC charge/beam/impact | | |
| Ground combat / invasion | `battle/BattleOverlay.module.css` (unit death block, T-0165), `battle/GroundDeathFx.tsx` (sounds), `invasion/InvasionOverlay` | drop, dust, shells; death = flash and gone (T-0165) | | |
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

## 3. Adding a signature

The foundation is in place: one motion scale (`ds/tokens.css`), one answer to "may this play?"
(`shared/motion/motionPolicy.ts`), the "Faction animations" setting (Settings -> Display) and the guard
`styles/reducedMotion.test.ts` (every stylesheet with `@keyframes` handles reduced motion).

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
6. **QA** (below), a `docs/PROGRESS.md` section, commit.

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
uv run pytest -q tests/test_signature_fx_guard.py tests/factions/test_flows_<faction>.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed>
npx vitest --run src/domains/game-shell src/domains/battle src/shared/ui/SignatureMarks
```
