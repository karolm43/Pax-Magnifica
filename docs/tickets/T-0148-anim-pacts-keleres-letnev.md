---
id: T-0148
title: Animations - review of the old ones and the frozen faction and relic signatures (trial of GPT-6.3 Astra)
status: review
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

## Progress

- Part 1 started 2026-12-25 00:54:17 CET, `anim-lane`. Next: motion pass of both galleries and trace the battle events (ticket:72–79).
- `BattleVolley.tsx:990` has planned and stationary firing paths; share the same shot renderer for both. `yin.py:476` gives a hit, not a kill. `muaat.py:1042` lacks a source; show arrival only. Starting isolated galleries on 8120/5290. No worktree graph; traced directly.
- `SignatureShot.tsx:5` covers five resolved cards (`battle_units.py:308`, `battleAssign.ts:63`); live gallery playback is being observed through animated DOM traces (no legacy screenshots). Next: wire the volleys, stage five notes and the launch redraw. `activity.py:2191` preserves the Devotion target in detail.
- Ran all 80 original gallery buttons, the Orchestra portrait and the four scene views including both Proxima targets. `DevFxPage.catalog.ts:139` now seeds the new notes; `useBattleFx.ts:260` carries the resolved weapon with each die and `BattleVolley.tsx:1360` paints it. Five notes and the launch redraw drawn. Next: route/end tests, QA and indexed proofs.
- Motion review recorded. Added two-use / wrong note / cleanup cases in `KeyMomentStage.weld.test.tsx:150`, volley identity and lifetime cases in `useVolley.test.ts:35`, gallery buttons in `DevFxPage.test.tsx:90`. Running ticket QA; expect the rows-only guard to need the orchestrator's R64 paste.
- `test_signature_fx_guard.py:50` reports the five missing rows (2 pass / 1 fail). All 11 new/revised previews played from the buttons on :5290, no browser exceptions. Next: build and proof gallery; final QA outcomes below.
- `tsc` green. Fixed ESLint's two floating timer callbacks (`useVolley.test.ts:51`, `KeyMomentStage.weld.test.tsx:176`). Vitest scope: 120 files green including all new cases; two unrelated tool imports (`fxSheetsViews.test.ts:29`, `fxGeometryViews.test.ts:8`) report syntax errors and a manoeuvres case timed out. Isolate those three files serially, then finish the build and proofs.
- Serial retry: manoeuvres 27/27; both `scripts/fx-*.mjs:1` have a hashbang and CRLF, native Node import works but Vitest transform fails. Last targeted run will use Vitest's external dependency option for the two unmodified scripts. No scripts or configs edited.
- ESLint green. The third Vitest run still failed on the two tool imports; stopped there. Inspected the eleven proof images together (`frontend/test-results/T-0148/index.html`). No additional captures. Final build result and handoff next.
- Part 1 implementation and review handoff ended 2026-12-25 01:10:55 CET on `anim-lane` at `cc57fdc7`. Stop for the user; no Part 2.

## Result

Part 1 risks: false triggers / two consecutive notes / stale effects (signature routing and end tests), upgrade or surface confusion, invented hits (volley tests), off-screen targets (gallery previews). No save schema, bot, rules or request changes: use public facts only, not client guesses. No live multiplayer or reload run.

### Paste into R64 §64.5 (five additions and one replacement)

| Component id | Faction | Tier | Board effect |
|---|---|---|---|
| `breakthroughs:letnevbt` | The Barony of Letnev | B | Gravleash Maneuvers: the ship type in the note hooks around a moon and accelerates out of its gravity well on the owner's side (`gravleash`, battle). |
| `breakthroughs:muaatbt` | The Embers of Muaat | A | Stellar Genesis: plasma winds into Avernus, then a dark crust slides across the core. Placement and relocation show only the destination (`avernus`). |
| `promissory_notes:terraform` | The Titans of Ul | A | Terraform: terraces rise on the named planet, water breaks through and green spreads from the middle (`terraces`). |
| `units:mahact_mech` | The Mahact Gene-Sorcerers | A | Starlancer: a disruption staff strikes the activator's command colour and a bar closes across it at the activated system (`starlancer`). |
| `abilities:devotion` | The Yin Brotherhood | B | The chosen cruiser or destroyer drives into the ship named by the hit, which recoils but is not shown destroyed (`devotion`, battle). |
| `units:naaz_mech` | The Naaz-Rokha Alliance | B | At space combat start the deck clamps release, the mech flips, two swept vanes open and blue jets lift Z-Grav Eidolon (`eidolon`, battle; replace existing row). |

Battle shots are not more `ability_used` keys. Suggested accompanying prose: Each combat die uses the resolved roll's card name and base type. Eidolon fires a copper rail dart; Z-Grav leaves paired blue loops; Maximum combines four cutting edges into one green lance in space or on the ground. Memoria I fires through two violet sights that appear from the far end of the shot first. II stretches this reverse sequence to five larger, nested lenses and a heavier rose core. Both also use the fast barrage timing. The hit pulse is conditional on the existing bolt; it does not assign a casualty.

### Paste into ANIMATIONS_LORE (idea and source per effect)

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `signature:breakthroughs:letnevbt` | Gravleash — one ship's roll bonus | A red orbital plot bends its real hull into a tight turn. | yes | `cardLore.ts:428` — Farran risks the gravity well. | A short slingshot instead of another number on the dice. |
| `signature:breakthroughs:muaatbt` | Stellar Genesis — Avernus arrives | The hot disc cools behind its bright forward rim. | yes | `cardLore.ts:438` — plasma spirals inward. | Shoot the ignition nearly edge-on. |
| `signature:promissory_notes:terraform` | Terraform — attach and improve a planet | An isometric slice of stone greens around a waterfall. | yes | `cardLore.ts:221` — ridges and fresh water. | Compress three cycles of geological change into sunrise. |
| `signature:units:mahact_mech` | Starlancer — end the activator's turn | Staff, lightning and a closing horizontal bar over the command token. | yes | `cardLore.ts:664` — stripping command codes. | Lock the order rather than explode the mech. |
| `signature:abilities:devotion` | Devotion — sacrifice for one hit | An accelerating hull meets the target in one bright seam. | yes | `yin.py:442–477` — named sacrifice and restricted hit. | Keep the target on screen; sustain remains possible. |
| `signature:units:naaz_mech` | Eidolon — flip into space form | Clamps part and foil wings open around the unchanged piece. | yes | `cardLore.ts:681` — kicks off the carrier. | Give the airborne form a different silhouette. |
| `volley:naaz_mech` | Eidolon — ground fire | Twin copper rails feed one dart through chevrons. | yes | `cardLore.ts:615` — shared railgun. | A paired weapon with one point of impact. |
| `volley:naaz_mech_space` | Z-Grav Eidolon — space fire | Opposed blue loops turn around the flight line. | yes | `cardLore.ts:681` — blue thrusters. | Carry the blue of the launch into combat. |
| `volley:naaz_voltron` | Eidolon Maximum — both theatres | Four nested diamonds and four blades close into one point. | yes | `cardLore.ts:616` — four frames lock together. | Combine the energy, never multiply the hit. |
| `volley:nomad_flagship` | Memoria I — combat and barrage | Two violet clock sights open backwards along the line. | yes | `cardLore.ts:641` — tracks fighters before launch. | The target end knows the future first. |
| `volley:nomad_flagship2` | Memoria II — upgraded fire | Five bigger, nested rose clocks and a wider core. | yes | `units/pok.json:850` and `cardLore.ts:641` — upgraded Memoria. | More temporal echoes, not extra rolls. |

### Motion review

Chromium, 2560×1440, isolated Vite. I used live playback traces (animated elements, their motion across the stage, opacity and sequence), not recordings or saved frames of old work. This is a timing/composition review, not a direct video viewing or an art/colour sign-off. Map unless marked otherwise. Verdict refers to the incoming version.

| Entry | Verdict | Why |
|---|---|---|
| Mitosis | keep | The outward split resolves quickly into a small, legible landing. |
| Letani Miasmiala | keep | The slower growth across several systems makes the production footprint readable. |
| Raid Formation | fix | Delay the departing pieces slightly so they do not get lost under the arriving formation. |
| Mirik Aun Sissiri | keep | The turn into formation is a good way to make many ships move as one. |
| Liberate | fix | Give the landing more separation from the rising flag. |
| Lyra Keen | keep | The guardian rise gives the scattered lance strikes a common origin. |
| Lyra Keen · battle | fix | The outgoing lances and departing casualties compete in the middle of the beat. |
| Devour | redraw | The victim disappears so early that the mouth gets most of the time alone. |
| Vortex | keep | A readable pull ends in a convincing small collapse. |
| It Feeds on Carrion | keep | The prey travel and the final snap make this more than a spinning decal. |
| Homesick Phantom | keep | Reassembly before the phantom drifts off gives the fracture a second meaning. |
| Breachopen | keep | The paused tear before the token drop reads like a place being made. |
| Breachignite | keep | The fold and central flare make ignition distinct from opening. |
| Breachquiet | fix | The long fade after folding could be shorter. |
| Breachseal | keep | The stitch after withdrawal gives closure a definite endpoint. |
| Sever | fix | The busy closing mouth lasts too far into the shear. |
| Ta Zern | keep | Building interference before the outward shards makes the collapse earned. |
| Oceanbound | keep | The spread is shallow enough to let the two sides coexist. |
| Eanautic | keep | The traveller exiting one pool and surfacing in another explains the route. |
| Watcher | fix | Hold the closed wing briefly before all the card fragments disperse. |
| Watcher · battle | keep | The compact wing fold reads well as an interruption in the fleet. |
| Conservator Procyon | keep | The staggered settles work across several separated pockets of mist. |
| Void Tether | keep | The recoil is what makes the endpoints feel physically joined. |
| Plots Within Plots | keep | It lands quietly without giving the hidden card undue attention. |
| Sharsiss | keep | The later stab has a strong contrast to the gradual coil. |
| Dimensional Splicer | redraw | The tiny outward flick is over before the opening has registered. |
| Riftwalker Meian | keep | The two distinct openings make the exchange trackable even in a busy crossing. |
| Alpha wormhole token | keep | The closing ripple leaves a clear opening for the incoming token. |
| Beta wormhole token | keep | Matching Alpha's rhythm makes it feel like the same operation. |
| Gamma wormhole token | keep | The same paced transfer is preferable to a third competing motion language. |
| whdelta | fix | The opening lacks the held token beat of the other three. |
| Production Biomes | redraw | The coin departures obscure the sense of a biome growing. |
| Harrugh Gefhara | fix | The repeated falling coins keep going after the caravan has made its point. |
| J.N.S. Hylarim | keep | The delayed outgoing strike separates the cause from the extra hit. |
| Rin, the Master's Legacy | keep | The tank fills before the cards sink, which makes the exchange easy to follow. |
| Artemiris | redraw | The payment clears halfway through and leaves almost nothing to read. |
| Kuuasi Aun Jalatai | keep | A compact seal turns into a broad, directional dive. |
| Harka Leeds | keep | The fan returning around the kept card is a clear selection gesture. |
| Odlynn Myrr | fix | The pillar wave, gavel and burst could use more breathing room between them. |
| Assimilate | fix | The scan should finish before the glitch so the replacement is the last thing moving. |
| The Helmsman | fix | The drifting shadows draw attention away from the much more informative materialisation. |
| Munitions Reserves | keep | The conversion into shells and recoil put the expenditure before the result. |
| Darktalon Treilla | keep | The gradual second rank suggests mass without needing a dramatic impact. |
| Edict | redraw | The token crosses so quickly that the rotating helix reads as the main event. |
| Airo Shir Aur | keep | A pull with a distinct lock at the far end tells the forced movement clearly. |
| Ambush | keep | The crossing fire has direction and concludes with a clean break. |
| Ipswitch, Loose Cannon | fix | The empty berth holds too long when there is no wreck to assemble. |
| Ipswitch, Loose Cannon · battle | fix | Stagger the plate assemblies more so they can be followed separately. |
| Star Forge | keep | The central heating opens out neatly into the two real ships. |
| Adjudicator Ba'al | keep | The tension between inward collapse and outward shock gives this rare event scale. |
| Foresight | fix | Shift the token arrival later so the ship echoes clear first. |
| The Oracle | keep | Narrowing the pupil while the waves spread is an effective counter-motion. |
| Eidolon · launch | redraw | The old vertical flip traded one identical outline for another; the space form needs a wider silhouette. |
| Hesh and Prit | fix | The debris is still active as the relic and cards emerge. |
| Technological Singularity | fix | The quick disappearance leaves the copied technology with too little lead-in. |
| UNIT.DSGN.FLAYESH | keep | Infection advances locally before the final break, making the spread comprehensible. |
| The Thundarian | redraw | The central contraction needs a more recognisable reversal of the previous action. |
| Ahk-Syl Siven | keep | The slow-to-fast rewind and separate unlock are an excellent two-beat explanation. |
| Sharsiss Hollow | keep | Converging facets followed by the outward heat give the shell real tension. |
| Orchestra | keep | The strings going slack before the cut make the change of control readable. |
| Orchestra · portrait | fix | Shorten the first portrait turn to give the late plot reveal and slash more room. |
| Director Nel | fix | Cut some stutter so the packet and final fill read as the decisive action. |
| Survival | keep | A light call and a spatially separated response say enough. |
| Dispatch | keep | The concentrated charge broadens to a clean outward shot. |
| Deorbit Barrage | keep | The fan of falling bodies resolves neatly onto the named planet. |
| Gurno Aggero | fix | The cooling plates occupy much of the second half after the relay fires. |
| Exotrireme II | fix | Separate the sacrifice and the two disappearances by a fraction more. |
| Sh'val, Harbinger | keep | The short dive followed by a much longer scar sells the impact. |
| Orbital Drop | keep | The soldiers stand only once the capsule motion has stopped. |
| Jace X, 4th Air Legion | fix | The late beam tail hangs around after the important token lifts. |
| Awaken | keep | The rising structure is a good still endpoint after a restless opening. |
| Ul the Progenitor | keep | The plate lock supplies weight between the rise and the firing stroke. |
| Reclamation | keep | The transition from stamp to rising structures keeps the reward visible. |
| Mathis Mathinus | fix | The last spinning glyph distracts from the more conclusive crown stamp. |
| Peace Accords | fix | The late frond spread grows wide enough to compete with neighbouring systems. |
| Xxekir Grom | redraw | A single repeated shell entrance does not distinguish the placements over time. |
| Indoctrination | keep | The shell gives the replacement a readable interval between soldiers. |
| Dannel of the Tenth | keep | The separate opening pods let the simultaneous landings stay legible. |
| Mageon Implants | keep | One card peeling off before the fan sinks tells the theft without a reveal. |
| Kyver, Blade and Key | fix | Ease off the shadow drift when the key splits so the card gets the last word. |
| Stellar Converter | keep | The sustained charge makes the sharp planetary break feel irreversible. |
| Galvanize rally: ground round | fix | The shell and dirt impact outlast the rally by enough to steal the emphasis. |
| Galvanize rally: space round | keep | The rally precedes the missile flight instead of competing with the impacts. |
| Proxima Targeting VI volley · opponent | keep | The lock, descent and burst are three clearly separated actions. |
| Proxima Targeting VI volley · own | keep | The ward breaking before the burst distinguishes cancelled hits. |
| Al'raith Ix Ianovar: The Fracture | fix | Drop the second glitch on the title so the eye and the text do not fight. |

### Files and handoff

- `frontend/src/domains/battle/`: `SignatureShot.tsx` + `SignatureShot.module.css` (new), `BattleVolley.tsx`, `useBattleFx.ts`, `useVolley.test.ts`, `BattleSignatureFx.tsx` + `BattleSignatureFx.module.css`, `battleSignatureStore.ts`.
- `frontend/src/domains/game-shell/components/KeyMoments/`: `signatureFx.ts`, `keyMoments.ts`, `heroBoardFx.ts`, `KeyMomentStage.tsx`, `KeyMomentStage.weld.test.tsx`. `PhaseSweep.module.css` untouched.
- `frontend/src/shared/ui/SignatureMarks/`: `SignatureMarks.tsx`, `FieldArt.module.css` (new); `frontend/src/domains/map/components/layers/`: `HeroBoardFxLayer.module.css`, `HeroFxMarks.tsx`.
- `frontend/src/pages/`: `DevFxPage.tsx`, `DevFxPage.catalog.ts`, `DevFxPage.module.css`, `DevFxPage.test.tsx`. This ticket only in docs. Eleven stills (clean stage at a 2560×1440 viewport) and `index.html` in ignored `frontend/test-results/T-0148/`; links open the live entries. The firing range is a labelled volley preview, not a game roll: one miss and one hit. Sky highlights can reduce contrast on the thinner sights.
- No jump note in `src/core/hooks/factions/nomad.py:202` or repair note in `naaz.py:701` in this checkout. No guessed jump/repair, no fabricated `lost` ship. Only the launch flip is redrawn; the independently identified volley effects cover all five units. No Part 2 work. User viewing and choice of direction still pending.

Restart only if the preview servers are down, in two PowerShell windows:

```powershell
Set-Location 'C:\Users\Karol\Desktop\pax-anim-lane'
uv run python scripts/e2e_server.py --port 8120
```

```powershell
Set-Location 'C:\Users\Karol\Desktop\pax-anim-lane\frontend'
$env:CUSTODIAN_BACKEND='http://127.0.0.1:8120'
npm run dev -- --host 127.0.0.1 --port 5290 --strictPort
```

Open `http://127.0.0.1:5290/dev/fx` (e.g. `?fx=volley:nomad_flagship2` or `?fx=signature:breakthroughs:muaatbt`); `http://127.0.0.1:5290/dev/scene-fx` is unchanged.

### QA outcome

- `npm run build` passed (5m 46s); Vite warned about chunks larger than 500 kB.
- Ticket TypeScript and ESLint commands passed (ESLint after fixing the two timer callbacks). `git diff --check` clean apart from line-ending warnings.
- Ticket Vitest scope: 120/123 files passed on the first run, 1,372 tests passed, including all new cases. One manoeuvres timeout passed on serial retry (27/27). Two suites still fail before collecting tests: `fxGeometryViews.test.ts:8`, `fxSheetsViews.test.ts:14`, `SyntaxError: Invalid or unexpected token` importing existing `frontend/scripts/fx-sheets.mjs`. Native Node 24.18.1 imports it; same failure in serial Vitest and with Vitest's external dependency option. Stopped after three red runs. No change to those tests or scripts.
- `uv run pytest -q tests/test_signature_fx_guard.py`: 2 passed, `test_every_recipe_has_a_row` fails on exactly the five additions above. Orchestrator: paste the R64 rows before rerunning. No Playwright suite, full pytest, full Vitest, or live game. No commit.

### Anti-vacuity

The new tests exercise the production stores, exact mark and weapon identities, a nonmatching key/name, misses, repeat use and expiry. No production revert run; stopped at the red-run budget.
