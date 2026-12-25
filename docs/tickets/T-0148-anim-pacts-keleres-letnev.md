---
id: T-0148
title: Animations - review of the old ones and the frozen faction and relic signatures (trial of GPT-6.3 Astra)
status: done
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

Part 2 direction (user, 2026-12-25): "fajne niech robi niech też zrobi hero mahactów w tym drugim przeglądzie od nowa i niech będzie najbardziej cool jedyna uwaga animacje mają mieć wagę więc trochę terraform i stellar genesis nie rozumiem".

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

- Style guard follow-up started 2026-12-25 12:37:37 CET. Reworded the Shard transfer in `CardSignature.tsx:47` and its status assertion, checked the other captions and updated only the eight requested counts in `rawColourBaseline.json:17` onward. Next: styles and KeyMoments Vitest, app TypeScript and CardSignature ESLint.
- Style guard follow-up ended 2026-12-25 12:38:39 CET. Both guards and all requested QA passed. Ready for review.

- Follow-up started 2026-12-25 12:26:17 CET. `KeyMomentStage.tsx:772,860`: intake can append in the same commit that releases an older card. Next: remove only the released prefix and verify the two-card order under StrictMode.
- Prefix release and `KeyMomentStage.weld.test.tsx:285` written. Temporarily restored the old clear for the targeted anti-vacuity run.
- Old clear lost the Shard status at `KeyMomentStage.weld.test.tsx:301`. Restored the functional slice. Next: app TypeScript, two-file ESLint and KeyMoments Vitest.
- App TypeScript and all 395 KeyMoments tests passed. Removed a redundant test-only non-null assertion at `KeyMomentStage.weld.test.tsx:297`; next: recheck lint.
- Follow-up ended 2026-12-25 12:28:33 CET. ESLint passed on both files. Ready for review.

- Attempt 2 started 2026-12-25 12:11:27 CET on `anim-lane`. Functional fixes only. Next: trace `KeyMomentStage.tsx:160` and all card recipes against live notes; no local graph.
- Traced all eight card recipes. `control.py:132` can draw a relic on first Fracture control, including Quantumcore (`relics_passive.py:470`); `movement.py:454` says `jumped`; `triggers.py:340` adds the automatic gain note. Next: use the parking queue and exercise the real stage/layer with these facts.
- `KeyMomentStage.tsx:161` now resolves the variant for parking; all card recipes wait, repair does not. `MahactFxMarks.tsx:106` keeps the lock with no stacks and scopes gradients per instance. `HeroFxMarks.tsx:1081` no longer makes up a token. Battle keys and weapon lookup updated. The edit tool denied `tests/test_signature_fx_guard.py:19` even separately; orchestrator needs to add `|relics`. Next: regression tests and temporary production reversions.
- Added stage-to-layer and battle tests (`KeyMomentStage.weld.test.tsx:202`, `BattleSignatureFx.test.tsx:37`), missing-victim and gradient coverage. Next: targeted mutation run (temporarily reverse endpoints, parking, keys, token and prison), restore, then QA. R64 rows now present.
- First mutation run: nine intended failures; Starlancer's failing SVG matcher threw instead of printing the diff (`signatureMarks.test.tsx:28`). Restored all except the token fallback for a numeric assertion. Guard 2 pass / 1 fail: the three relics only. Next: check remaining card flags, restore, run final checks.
- Second mutation run confirmed the false token (1 instead of 0), early cards and absent repair (`KeyMomentStage.weld.test.tsx:225`). All temporary mutations restored. Next: scoped Vitest, changed-file ESLint and app TypeScript.
- Attempt 2 ended 2026-12-25 12:23:14 CET. Frontend QA green (1,170 tests); only the denied guard edit remains. A read-only check with `|relics` added to `tests/test_signature_fx_guard.py:19` found zero discrepancies. Next: orchestrator applies that line and reruns the guard.

- Part 2 started 2026-12-25 01:16:42 CET at `a4c1d99e`. Part 1 watched and approved with the direction above. First: Airo Shir Aur, `leaders/pok.json:1110`, `cardLore.ts:22`.
- `activity.py:1301` identifies the fleet by its loss at the origin; `MahactFxMarks.tsx:65` now draws the arriving stacks in that player's colours under the Archon's hand. Next: visual inspection and planets. `DevFxPage.catalog.ts:145` named Arinam, not Meer; `PlanetCirclesLayer.tsx:30` gives token worlds their own centres. Check these against the painted map.
- First three-frame visual pass: Meer and Avernus line up with the planet art. Replaced the transient ocean with a held blue disc and tightened the hero preview onto both hexes. `SignatureShot.module.css:17` now winds up before launch, `BattleVolley.tsx:1210` times the reaction to arrival; revisited Starlancer, Gravleash, Devotion and launch. Next: visual checks, then the remaining notes (`triggers.py:340` supplies implicit notes).
- Inspected start/contact/settle sheets for the hero, revised planets and Part 1 marks and volleys. In both close and whole-board cameras the Terraform spot coincides with Meer, not Arinam (`HeroFxMarks.tsx:44`). `CardSignature.tsx:18` follows the hand or strategy surface, with a public fallback. Added the off-board and on-map signatures, including the return flip and the two Absolute Synergy transitions. Next: visual sheets, T-0917 jump/repair, tests and QA.
- T-0917 previews implemented (`NomadFxMarks.tsx:28`, `signatureFx.ts:730`); waiting for live notes on merge. `winnu.py:368` is a private passive link, `:417` is an infantry placement and the PAX action is neither. Separated these and added routing/expiry tests (`KeyMomentStage.weld.test.tsx:150`). Next: typecheck, passive link test, visual sheet and remaining QA.
- Checked the card sheet, fixed clipping during wind-up. Chose Edict from the redraw list (`mahact.py:222` names the defeated player); the token now carries their colour. Fixed the first typecheck's two-endpoint mark exclusion (`HeroFxMarks.tsx:984`); added tests for both jumps, Edict and the private gate. Next: map/battle sheet, lint, Vitest, guard and build.
- TypeScript and ESLint green. Guard 2 passed / 1 failed: still missing the five Part 1 rows plus fourteen new keys. `test_signature_fx_guard.py:18` also omits `relics` from its document regex. Next: finish visual inspection and check the scoped Vitest results, then build and handoff.
- 1,461 tests passed, including all new cases; two existing tooling suites fail at import as in Part 1. The start/impact/settle pass found a delayed token reveal (`SignatureMarks.module.css:289` starts departure invisible). Gave Recall its own withdrawal, lowered the touchdown height, shortened the assembly and prison wind-ups to stay in frame. Next: final gallery and production build.
- Final visual sheet checked: both tokens now appear before release; the open blades, armour and vanes fit. `frontend/test-results/T-0148/index.html:1` indexes 29 stills with replay links. Next: record build result, verify preview availability and close for review.
- Part 2 ended 2026-12-25 01:55:49 CET (39m 07s). Build passed, previews available, ready for review. Orchestrator handoff: `tests/test_signature_fx_guard.py:18` needs the relic prefix alongside the proposed rows; T-0917 supplies live jump and repair notes.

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

### Part 2

Start with [Benediction](http://127.0.0.1:5290/dev/fx?fx=hero:mahacthero), [Terraform](http://127.0.0.1:5290/dev/fx?fx=signature:promissory_notes:terraform) and [Stellar Genesis](http://127.0.0.1:5290/dev/fx?fx=signature:breakthroughs:muaatbt).
The Terraform fixture pointed at Arinam, above and left of Meer. The new fixture and caption use Meer; both close and whole-board views put the ring on the named disc. Avernus is a token, not a printed planet. Its placement and hit disc move together; the public note has no former position, so there is no invented journey.

**R64 §64.4 replacement, Airo Shir Aur.** A golden hand opens over the source. Three lines of command draw the displaced side's surviving stacks, in their own colour, into the adjacent system. Six blades of a prison meet on the combat hex at 3.4 s, kick back and settle around the `NO RETREAT` seal. No casualty sequence. An old entry without the displaced player does not conjure a fleet.

**R64 §64.5.** First two rows supersede Part 1; Edict replaces the existing row. Keep Part 1's other three additions and Eidolon replacement. The last fourteen are new.

| Component id | Faction | Tier | Board effect |
|---|---|---|---|
| `promissory_notes:terraform` | The Titans of Ul | A | Survey the named planet, raise the crust, flood the disc and settle green continents. Name, +1 resource, +1 influence and all three traits stay together (`terraces`). |
| `breakthroughs:muaatbt` | The Embers of Muaat | A | Stellar Genesis: plasma condenses into a rim-lit world at the actual token centre. The name Avernus and arrival caption identify the destination on placement or relocation (`avernus`). |
| `abilities:edict` | The Mahact Gene-Sorcerers | A | Crimson pincers grip the defeated player's command token, pull back and ram it into a vacant fleet slot (`edict`, battle window). |
| `promissory_notes:dark_pact` | The Empyrean | B | Two trade goods separate from the note, one per named partner, only on the bonus (`darkPact`). |
| `promissory_notes:blood_pact` | The Empyrean | B | Four votes rise behind the note when the bonus applies (`bloodPact`). |
| `breakthroughs:keleresbt` | The Council Keleres | A | Sensor towers rise over Mecatol, the blast doors close and Custodia Vigilia is identified as gained exhausted (`vigilia`). |
| `leaders:mahactcommander` | The Mahact Gene-Sorcerers | B | Il Na Viroset: two command tokens collide and leave the reactivated system as the turn ends (`recall`). |
| `abilities:telepathic` | The Naalu Collective | B | The zero seal stamps the strategy card and announces first initiative (`telepathic`). |
| `technologies:lgf` | The Winnu | A | The palace gate folds in and the placed infantry lands on Mecatol (`lazax`). Separate passive alpha and beta marks follow the desk's private links, not the exhaust animation. |
| `breakthroughs:yinbt` | The Yin Brotherhood | A | Twin halves of the alliance seal lock together above the granted faction and commander from the note (`alliance`). |
| `relics:shard` | Relic | A | A golden shard strikes the throne. Identify the recipient, +1 VP and, on transfer, the previous holder (`shard`). |
| `relics:obsidian` | Relic | B | The black blade and a secret back move together; draw or discard without exposing the face (`obsidian`). |
| `relics:thesilverflame` | Relic | A | A silver flame contracts then flares above the recorded outcome: a point on 10, home system purged otherwise. No second die (`silver`). |
| `units:naaz_mech_space` | The Naaz-Rokha Alliance | B | The wings fold. Eidolon lands on the owner's side in combat or on the named system afterwards (`touchdown`). |
| `breakthroughs:naazbt` | The Naaz-Rokha Alliance | A/B | Four plates close around the mech for Absolute Synergy (`maximum`, A). On the separate repair note the clamps seal a hot breach (`refit`, battle, B); on loss the card returns (`returnFrame`, B). |
| `units:nomad_flagship` | The Nomad | A | Memoria: the destination clock opens first, space folds and the flagship recoils into the end of the reported hop (`memoria`). |
| `units:nomad_flagship2` | The Nomad | A | Memoria II: three counter-rotating dials and delayed echoes of the same hull across the two ends of the hop (`memoriaII`). |

Blood Ties: nothing to add. `winnu.py:155` is permission, not a second Custodians event. T-0917 remains necessary for actual Memoria hops and Maximum repair; the preview and tests use its contract. The existing space-to-ground note also works with the system embedded in the text.

**ANIMATIONS_LORE rows** (replace the hero, Edict and Part 1 planet descriptions). Line numbers in the source column refer to `frontend/src/entities/lore/cardLore.ts` unless a different file is named.

| id | card - what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:mahacthero` | Benediction - force the two fleets into combat | A raised hand pulls the moving player's stacks into a six-bladed lock. | yes | 22; `leaders/pok.json:1110` | The single gesture that turns an army against itself is larger than the fleet it commands. |
| `signature:promissory_notes:terraform` | Terraform - attach and improve | A surveying ring encloses the planet; stone lifts, water floods in and coastlines settle. | yes | 221 | Three cycles of change happen on the existing world, not a floating diorama. |
| `signature:breakthroughs:muaatbt` | Stellar Genesis - place or relocate Avernus | A vortex condenses at the token, darkens, then burns through its rim. | yes | 438 | Show the moment gravity takes hold before the crust cools. |
| `signature:abilities:edict` | Edict - take a command token | Pincers close on the loser's triangle and force it into a gold recess. | yes | `mahact.py:222` | Carry the prison motif from the hero into the fleet pool. |
| `signature:promissory_notes:dark_pact` | Both partners gain a trade good | A matched pair of coins separates over the actual note. | yes | 192 | The cargo changes hands without a visible crew. |
| `signature:promissory_notes:blood_pact` | Add four votes | Four red standards rise as one behind the note. | yes | 186 | The delegation stands without a spoken instruction. |
| `signature:breakthroughs:keleresbt` | Gain Custodia Vigilia | Spires rise in sequence; the relay lights switch on. | yes | 429 | Armoured doors close under a skyline of instruments. |
| `signature:leaders:mahactcommander` | Activate again, return two tokens | A second command converges with the first; both lift away. | yes | 55; `mahact.py:810` | A second order overtakes the first, not another fleet move. |
| `signature:abilities:telepathic` | Take first initiative | A zero strikes and settles on the card. | yes | 517, 577 | One shared thought turns into a physical seal. |
| `signature:technologies:lgf` | Gate Folding - place infantry | Palace pillars close around a luminous aperture; infantry touches down. | yes | 362 | The old transit works wake under the capital. |
| `signature:breakthroughs:yinbt` | Receive an alliance ability | Two identical halves meet above the exact ability source. | yes | 449 | Another brother takes the place of the first. |
| `signature:relics:shard` | Gain or transfer a point | The faceted fragment seats in the throne under the new holder's name. | yes | 852 | One piece carries the authority of the whole. |
| `signature:relics:obsidian` | Draw or discard a secret | A dark blade crosses the back of the card. | yes | 860 | The promise stays private even in the public animation. |
| `signature:relics:thesilverflame` | Resolve the recorded roll | A compressed cold flame blooms above the consequence. | yes | 863; `relics_actions.py:571` | Leave the physical roll to the table and show only the aftermath. |
| `signature:units:naaz_mech_space` | Return from space form | Vanes fold, boots land and the platform sends out two ripples. | yes | 681 | The launch in reverse, with the weight back on the boots. |
| `signature:breakthroughs:naazbt` | Assemble Maximum | Four armoured sections lock around a single piece. | yes | 419, 616 | Synchronised operators turn four movements into one. |
| `signature:breakthroughs:naazbt:repair` | Repair Maximum | Clamps close across a red breach and a green cross settles. | yes | `naaz.py:701`, T-0917 | Reuse the assembly's interlocking edges to mend the machine. |
| `signature:breakthroughs:naazbt:return` | Return the card when Maximum is gone | The green card slides away from the field. | yes | `naaz.py:718` | The machine is gone, the shared control returns. |
| `signature:units:nomad_flagship` | Memoria - jump | The exit clock opens before the entry, and the flagship draws the two apertures together. | yes | 641; T-0917 | It knows the destination before it moves. |
| `signature:units:nomad_flagship2` | Memoria II - jump | Nested rose dials run against one another and the ship leaves two temporal echoes. | yes | 641; T-0917 | Carry the upgrade's reverse-order volley lenses into the map. |

**Weight pass.** Starlancer buckles the order before sealing it. Gravleash lingers at the well before accelerating, the Devotion ram winds back and the Eidolon launch overshoots. All five Part 1 weapons gain a charge and a stronger contact/rebound. The target response follows actual hit flags and the weapon's own arrival time. No additional hit, loss, roll, audio or external art.

**Files.** Under `frontend/src/`: `domains/game-shell/components/KeyMoments/{CardSignature,KeyMomentStage,heroBoardFx,keyMoments,signatureFx}` and `BottomHandDock/HandCard`; `domains/map/components/layers/{HeroBoardFxLayer,HeroFxMarks,MahactFxMarks,NomadFxMarks,WormholeLinkLayer}`; `shared/ui/SignatureMarks/{SignatureMarks,FieldArt.module.css}`; `domains/battle/{BattleSignatureFx,BattleVolley,SignatureShot.module.css,battleSignatureStore}`; `pages/DevFxPage` and its board and catalogue. Includes associated CSS modules and local tests. No engine changes.

**QA and handoff**

- `npm run build` passed in 6m 04s; Vite warned about chunks larger than 500 kB.
- `npx tsc --noEmit -p tsconfig.app.json` passed after fixing the jump mark type. Ticket ESLint plus `BottomHandDock/HandCard.tsx` passed. `git diff --check` clean.
- Scoped Vitest (`--maxWorkers=3 --testTimeout=20000`): 1,461 tests passed in 121 files. Two existing suites still fail before collection: `src/pages/fxGeometryViews.test.ts:8`, `src/pages/fxSheetsViews.test.ts:14`, `SyntaxError: Invalid or unexpected token` on the tooling import as in Part 1. No retries. Final visual tuning after these checks only changes motion timing and drawing geometry.
- Tests cover wrong notes, repeat use, expiry, a mid-animation feed refresh, both surfaces of the landing, the recorded Silver Flame outcomes, gain/loss on transfer, private gate visibility, tokens and both jump endpoints. No full suites, Playwright behaviour suite, live multiplayer/reload or separate 1080p pass. Visual inspection used the running gallery at 2560×1440, not live events.
- `uv run pytest -q tests/test_signature_fx_guard.py`: 2 passed, `test_every_recipe_has_a_row` failed. All 19 missing keys have a proposed row in this ticket. Orchestrator: paste both parts with the replacements above and include `relics` in the guard's `_COMPONENT` alternatives (`tests/test_signature_fx_guard.py:18`), or the three relics cannot match even with rows. No rules or guard edits here.
- `frontend/test-results/T-0148/index.html`: 29 unique linked stills across both parts, no leftover frames or helpers. Preview left running: `/dev/fx` and `/dev/scene-fx` on `127.0.0.1:5290`, backend `127.0.0.1:8120` (all returned 200). No commit or push.

### Attempt 2 — functional review

`KeyMoments/{signatureFx.ts,KeyMomentStage.tsx}`: all eight card recipes use `afterBattle`, including the detail-specific return. The stage consults the detail before parking and keys consecutive cards by player as well as entry and mark. No change to stacking or art. Coverage of the two windows:

| Mark | Can resolve with a window open? |
|---|---|
| `returnFrame` | Yes, space or ground loss/removal (`naaz.py:726–735`). The separate repair stays in battle (`:713`). |
| `shard` | Yes, invasion control can transfer it (`invasion.py:844`, `relics_passive.py:114`); a first Fracture control can also draw it (`control.py:132`). |
| `obsidian` | Yes, the same Fracture draw can give the relic during invasion. Loss can also require a discard (`relics_passive.py:301`). |
| `alliance` | Yes indirectly: the same draw can give Quantumcore, which grants the breakthrough (`relics_passive.py:470`, `yin.py:1626`). Scoring a public objective is the other trigger. |
| `darkPact` | Possible in either: commodity handover on the active turn (`empyrean.py:525–538`); the combat exclusion in `transaction.py:331` is for planets, not commodities. |
| `bloodPact` | No normal overlap: agenda votes (`empyrean.py:556`). |
| `telepathic` | No normal overlap: end of strategy (`naalu.py:143`). |
| `silver` | No normal overlap: a separate ACTION (`relics_actions.py:547`). The same parking rule protects against delayed feed delivery for all three. |

`map/components/layers/{MahactFxMarks,HeroBoardFxLayer,HeroFxMarks}.tsx`: local gradient IDs, prison and seal even without ships, no guessed Starlancer token. `battle/{BattleSignatureFx.tsx,useBattleFx.ts}`: remount the animated children per run and resolve the weapon once per roll. Tests: `KeyMomentStage.weld`, `MahactFxMarks`, `signatureMarks`, `BattleSignatureFx`. Memoria's direction was already correct; the real layer now verifies both ends from the `jumped` note. Shard and official Obsidian fixtures use `activity.py:1167,1512–1550,2283` and the nested hook order, without a fabricated victim.

**Engine follow-up:** the official automatic Obsidian draw gets its note from `triggers.py:424,340`. The PAX gain hook lacks `covers` (`relics_passive.py:239–252`); a manually answered give-back also bypasses `_run_visible` (`triggers.py:1242`). Neither path explicitly notes the draw. To guarantee a signature there, emit the draw note in the shared successful draw path; do not infer it from a gain alone. No engine edits.

**QA:** app `tsc` and ESLint on all 11 changed TS/TSX files passed. Vitest on KeyMoments, SignatureMarks, map layers and battle passed 1,170/1,170 (100 files; jsdom canvas and Router warnings). `git diff --check` clean. No build, pages suites, Playwright, stills, server runs or commits.

**Guard resolved:** the orchestrator added `relics` to the guard and reported 3 passed.

**Follow-up:** `KeyMomentStage.tsx:861` removes only the parked prefix just queued. A card received in the same render that closes combat now follows the older card exactly once, verified under StrictMode in `KeyMomentStage.weld.test.tsx:285`. App TypeScript and two-file ESLint passed; KeyMoments Vitest passed 395/395 in 25 files.

**Style guard follow-up:** Shard transfers now say “mentak takes it from sol, +1 VP” with the actual player names. Updated the status test; no other ticket caption needed a change. No artwork was recoloured. Raised `frontend/src/styles/rawColourBaseline.json` for exactly eight files: `SignatureShot.module.css` 5, `CardSignature.module.css` 8, `CardSignature.tsx` 25, `MahactFxMarks.tsx` 31, `NomadFxMarks.tsx` 7, `WormholeLinkLayer.module.css` 6, `FieldArt.module.css` 1 and `SignatureMarks.tsx` 109. App TypeScript and `CardSignature.tsx` ESLint passed. Styles and KeyMoments Vitest: 464/464 passed in 32 files, including both guards.

### Anti-vacuity

Temporary production mutations, all restored before the green scoped run:

- Swap `MemoriaJump` endpoints → `Memoria flies from the reported source to the gain, not in area order` failed on `data-origin`.
- Drop detail in `playsAfterBattle` → `Maximum repairs in battle while the card return waits for combat to close` saw an early return. Parking the repair instead failed the same test on the missing battle glyph.
- Remove Shard/Obsidian parking → `Shard gain`, `Shard transfer` and `Obsidian draw` `waits out an invasion and plays once` all saw an early status. Remove the other card flags → the corresponding `announces the public outcome once, even across a feed refresh` cases failed before combat closed.
- Omit player from the key → `restarts the same card mark for a second player in one entry` reused the first node. Remove the battle anchor key → `restarts the glyph on consecutive repairs without an intervening render` reused the first glyph.
- Restore the ships gate → `binds the combat system and moves only the surviving stacks of the displaced player` lost the prison. Constant gradient prefix → `Benediction uses its own gradients when another copy is mounted` found duplicate IDs.
- Restore the owner fallback → `Starlancer shows only the named activator's token` counted one image instead of zero.
- Follow-up: revert to `setParked([])` → `plays the parked card then the card arriving with battle closure exactly once` failed at the second status (Shard missing after Maximum returned). Restored the functional prefix removal.
