---
id: T-0949
title: Eleven animations that could belong to anybody get a picture of their own faction (GPT-6.3 Astra)
status: review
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

## Progress

### Attempt 3 review fixes

- Verified `battle.py:2314-2319` and `crimson.py:409-425`: one grant note can cover several identical ships. `activity.py:2048-2057` and `crimson.py:969` identify the intruder or swap target, not the Crimson actor. Next: run the new Splicer and saga regressions on untouched Attempt 2 code, then correct the frontend only.
- Added grouped and mixed orders (`crimsonFx.test.ts:151`), both named-target captions (`keyMomentCaption.test.ts:283`) and timeline icons (`SagaCard.test.tsx:111`). Next: red run of those five cases before any production edits, avoiding temporary changes to the uncommitted lane.
- All five failed as expected before edits. `keyMoments.ts:562,974` now matches by unit fact and distinguishes the Crimson targets for saga attribution; `SagaCard.tsx:154` uses the Crimson icon. `KeyMomentStage.tsx:767` releases only the captured prefix. `FactionFxMarks.tsx:25` caps both casualty rows before sprite expansion; `DevFxPage.catalog.ts:509` no longer invents a victim. Next: verify the carrier sprite key and run scoped QA.
- Checked `cargo.ts:16` against the mixed-stack case in `FactionFxMarks.test.tsx:26`. Next: app typecheck, ESLint on all nine touched source/test files and two-worker Vitest on KeyMoments, map layers, DevFxPage and both saga files; inspect the final diff.
- TypeScript, ESLint and 648/648 Vitest cases passed, including `crimsonFx.test.ts:151`, `keyMomentCaption.test.ts:283` and `SagaCard.test.tsx:111`. Final diff inspected; whitespace checks clean, including both untracked FactionFxMarks files. Ready for review.
- Post-approval timing adjustment: `heroBoardFx.ts:124` runs 3.7 s, so `keyMoments.ts:567` must not repeat a scene for each identical hull. Added grouped and separate-order cases at `crimsonFx.test.ts:151`. Next: demonstrate the grouped failures, then preserve the count in one scene.
- Both grouped cases failed with two and six scenes respectively. `keyMoments.ts:566,623` now retains the entire count in one moment. `FactionFxMarks.tsx:368` already draws one representative. Next: app typecheck, two-file lint and two-worker KeyMoments and FactionFxMarks tests.
- Timing follow-up complete: app typecheck and lint passed, 445/445 tests green including both same-type orders (`crimsonFx.test.ts:161`). Ready for handoff.

### Review fixes in progress

- Review triage: `activity.py:2048` emits individual intruder losses; `:493-496,580,1649` expose the tactical step and net gains but no public skip or production source. `player_undo.py:147` replaces the branch. Next: group losses, match only evidenced combat orders, reconcile all three stage queues against the public branch, then clean up routes and test.
- `keyMoments.ts:531` now consumes grants by player and type within consecutive space-combat orders, not ordinary production. Confirmed `TacticalStep` values from `activity.py:828`. `KeyMomentStage.tsx:763` releases before pruning, including an undo closing combat. Removed obsolete routes and moved archive lookup to intake. Next: marks, gallery, regressions.
- `FactionFxMarks.tsx:44` budgets 76 moving strokes across a fleet. Removed route shadow and doubled sprite filter; restored tank dimensions, wing descriptions and payer-only gallery input (`DevFxPage.catalog.ts:519`). Next: trigger, address and branch regressions before scoped QA.
- Regression cases in `crimsonFx.test.ts:117`, `KeyMomentStage.blocking.test.tsx:143`, `heroBoardFx.test.ts:42`, `shellTankHeroMarks.test.tsx:20`, `keyMoments.test.ts:297` and `keyMomentCaption.test.ts:282`. Next: ticket guards, app typecheck, scoped ESLint and Vitest (two workers); no build or browser runs.
- Guards 9/9 and ticket ESLint passed. Typecheck exposed a final dead Icon rank in the saga card (`useLastSaga.ts:101`); removed it. Next: typecheck, lint the changed saga file and run the ticket Vitest paths.
- `tsc` and saga lint passed, ticket Vitest 774/774 in 62 files. Next: anti-vacuity on only the changed behaviors. Revert `keyMoments.ts:537,593` and `KeyMomentStage.tsx:775` in memory, then disable `resolvedBoardMoments` separately; no disk rollback of the uncommitted lane.
- First anti-vacuity run: all eight selected cases red with the old matching and cursor-only pruning. Next: disable the public handler (`keyMoments.ts:274`) and run just the eight live outcomes, then restore and verify the combined selection.
- Without `resolvedBoardMoments`, 11/11 outcome cases failed as expected (empty extraction or no Visionaria run). Next: combined selection without the in-memory transforms, then diff check and handoff.
- Combined selection 16/16 green; `git diff --check` clean. Ready for review. The limitations and engine fact needed for ambiguous orders are in Attempt 2.

- Located the live art: `HeroFxMarks.tsx:283,390` and `EmpyreanFxMarks.tsx:142` already draw early versions of the suggested motifs. Redraw those and stage eight new production board marks via `DevFxPage.catalog.ts:475` next. No graph in this worktree.

### Integration decision

- `T-0131-drop-five-faction-animations.md:18-22` records the removal of **all eight non-heroes**. `KeyMomentStage.tsx:890,1138` lacks Icon routing and adds captions to Crimson/Obsidian. Restoring live triggers (and exempting these from captions) goes beyond this preview's scope. Can the integration step after approval also touch that stage and the removal tests? Until then the eight run on the production map layer from `/dev/fx`, not from live events.
- `scripts/ui_refactor_dev.mjs:13` adds 2827 (8240); launch with that offset set to 2817 in memory only for the requested 5413/8230. Next: flight, frontier and planet scenes. `cardLore.ts:19,79,371,374,439,446` gives Ravin's degraded copies, flared gills, metal dust, black veins, white iron and the crystal plates.
- Redrew the three heroes (`HeroFxMarks.tsx:283,419`, `EmpyreanFxMarks.tsx:173`), set up the eight screening recipes (`heroBoardFx.ts:107`), map fixtures and layer dispatch. Next: draw the new scenes in `+FactionFxMarks.tsx` and `+FactionFx.module.css`, then focused checks and visual inspection. `leaders.ts:1137` identifies Ahk Ravin as the **agent**.
- Eight marks drawn (`FactionFxMarks.tsx:20` and following), including the PDS choice of Nanomachines and a successful paid research in Visionaria Select. `FactionFx.module.css:1` runs them on the layer clock. Next: app typecheck, targeted lint, affected vitest with two workers, gallery viewing on the copied-save server.
- First check found a circular type for the mark keys (`heroBoardFx.ts:33,107`); gave the table an explicit key union. Restarted the launcher with a load hook for `8230` after detecting its default `8240`. Next: recheck and screen the scenes.
- Lint clean. Moved the type guard inside the map callback (`HeroBoardFxLayer.tsx:472`) for TS narrowing. Matched the exact `const back` rather than the launcher's comment. Next: tsc and targeted vitest (2 workers); visual check follows.
- App tsc clean, 5 vitest files / 58 tests passed. Confirmed HTTP 200 on 5413 and 8230. Next: one pass at 2560×1440 through `DevFxPage.tsx:215` (real tiles and positions), no specs, six shots maximum.
- Screened all eleven on the gallery map, including the outer hexes, both garrisons and both frontiers. Six shots under `frontend/test-results/T-0949/`; moved the standard to the side away from the approaching fleet (`FactionFxMarks.tsx:133`) because the leading trail crossed the emblem. Next: exercise the map store on the copied game, no further shots, hand off.
- Exercised `MapRenderLayer.tsx:83` on `/game` via the client FX store with synthetic runs on the copied save. Perimeter 318, route to 101, Sem-Lore at 317, both planets of 316, three frontiers and no residual marks after stop. This save lacks Jol-Nar, so also checked the four tank slots against a seated player's home. Stopping for the screening.
- Step 3 approved. `activity.py:1984,2048,2055,2140` supplies the four dedicated events; `firmament.py:1058` distinguishes survival. `ralnel.py:480-490` names choices, `activity.py:1711` reports repairs. `crimson.py:417-425` opens production, not a confirmed build; `deepwrought.py:1157,1202` separates payment and the owner's gain. Next: route outcomes through the board queue, not generic offer notes.
- Wired the eight outcome detectors (`keyMoments.ts:548`) and the stage's existing signature queue (`KeyMomentStage.tsx:161,770`). Added repair, face-down exchange and payment-only states to `FactionFxMarks.tsx:222,282`. `web_game.py:683` exposes the research offer to the table. Next: replace T-0131 expectations, check undo, replay, clients, motion and the real stage.
- Replaced removal assertions and added wordless SVG and timing tests (`FactionFxMarks.test.tsx:19`, `KeyMomentStage.blocking.test.tsx:135`), including payment-only, one and two technology plates. `firmament.py:551-559` aggregates losses across holders, so Seethe uses neutral sprites. Next: ticket QA with two Vitest workers, no build or specs.
- Pytest 9 passed. The server restart interrupted Vitest before a result. Fixed the survivor fixture type (`keyMoments.test.ts:282`) and timer callbacks returning Vitest instead of void (`KeyMomentStage.blocking.test.tsx:157`). Next: finish frontend QA and docs handoff; the preview listeners are already down.
- App tsc and ESLint passed. Before the second restart Vitest reported a heap overflow and a palette failure (`tokenDiscipline.test.ts:160`). The redo tail was pruning state on every render when the network mock returned a fresh object. Compare the cursor only on a backwards step (`KeyMomentStage.tsx:767`). Next: stage test in isolation, migrate the screened inks to local palette tokens without changing colours, finish remaining scope.
- The isolated stage file passed 13/13. Preserved the screened colours as local RGB-channel tokens (`HeroBoardFxLayer.module.css:7`, `FactionFx.module.css:4`), with no baseline edits. Next: finish the interrupted Vitest scope excluding the passing stage file, check modified files, docs and rough gallery check.
- TypeScript and the touched-file lint are green after the cursor and palette changes. Remaining Vitest scope running. Next: single 2560×1440 gallery playback with an aggregate refresh count only (no frame times, specs or captures) and finish the text below.
- Finished: 752 more tests passed (61 files); 765 total including the stage. Documentation replacements below. The preview stopped on restart. The temporary gallery server and Chromium closed after checking Sundered (`FactionFxMarks.tsx:41`); zero listeners on 5413/8230. Ready for review; desktop GPU parity remains unverified.

## Result

**User decision, 2026-12-25:** all eleven accepted (“jak już je zrobiła to niech zostaną”). Keep Rin, Conservator Procyon and Xxekir Grom live. Restore Sundered, Subatomic Splicer, Ahk Ravin, The Icon, Neural Parasite (Obsidian), Seethe, Nanomachines and **Visionaria Select** to live play. This supersedes T-0054 and T-0131 for these eight, including the earlier explicit drop of Visionaria Select.

**Steps 1–2 screening record.** [Gallery](http://127.0.0.1:5413/dev/fx) (API 8230, copied game). The links below start playback when the preview is running. Watch at ×1; the names and controls are outside the animation.

1. [The Icon](http://127.0.0.1:5413/dev/fx?fx=moment:icon) — The spire rises, the white iron standard catches the wind and the newly built squadron rallies to it.
2. [Xxekir Grom](http://127.0.0.1:5413/dev/fx?fx=hero:xxchahero-te) — Two jade shells lock together, then lift to reveal batteries on Arinam and mechs on Meer.
3. [Nanomachines](http://127.0.0.1:5413/dev/fx?fx=signature:technologies:nanomachines) — Watch the silver dust at the growing edge of the PDS. This take shows the placement choice.
4. [Rin, the Master's Legacy](http://127.0.0.1:5413/dev/fx?fx=hero:jolnarhero) — The tank breathes through gills as the old cards sink and their replacements settle into the same slots.
5. [Visionaria Select](http://127.0.0.1:5413/dev/fx?fx=signature:breakthroughs:deepwroughtbt) — Payment travels north; the archive surfaces and returns a crystal plate while keeping its twin.
6. [Conservator Procyon](http://127.0.0.1:5413/dev/fx?fx=hero:empyreanhero) — Both frontiers receive tokens. Only the one with ships disappears beneath the wings and becomes a star chart.
7. [Ahk Ravin](http://127.0.0.1:5413/dev/fx?fx=moment:mirrorswap) — Follow the dreadnought and destroyer around opposite sides of the crossing; the red copies lag behind.
8. [Subatomic Splicer](http://127.0.0.1:5413/dev/fx?fx=signature:technologies:subatomic) — The same red seam now opens over the home dock and pushes out a replacement dreadnought.
9. [Sundered](http://127.0.0.1:5413/dev/fx?fx=moment:sundered) — The hulls cross the home border. Only red static comes out on the other side.
10. [Neural Parasite (Obsidian)](http://127.0.0.1:5413/dev/fx?fx=signature:technologies:parasite-obs) — A filament crawls out of the friendly infantry's shadow and folds the rival into the dark.
11. [Seethe](http://127.0.0.1:5413/dev/fx?fx=moment:seethe) — The strings lift the garrison together, then let go. The last thing to disappear into the tar is the PDS.

My favourite is Sundered: the breach that just built a ship becomes the thing that will not let one through.

- Screening files: `KeyMoments/heroBoardFx.ts`, map `FactionFxMarks.tsx` + `FactionFx.module.css`, `HeroFxMarks`, `HeroBoardFxLayer` and `EmpyreanFxMarks` with their styles, and `DevFxPage.{catalog,board}.ts`. No engine or launcher edits.
- QA: `tsc --noEmit -p tsconfig.app.json` and targeted ESLint passed; `vitest --run --maxWorkers=2` (DevFxPage, heroBoardFx, heroFxStage, shellTankHeroMarks, EmpyreanFxMarks) 58/58. Gallery loaded eleven marks without browser or asset errors; six 2560×1440 shots. The final flag direction adjustment was after the checks.

### Step 3 — live integration

The three hero routes remain live. All eight other scenes now use resolved public outcomes, `ENCORE_BOARD_FX` and the existing signature queue. `KeyMoments/keyMoments.ts`, `KeyMomentStage.tsx`, `signatureFx.ts`, `heroBoardFx.ts`, `FactionFxMarks` and its CSS; tests in `bastionFx`, `crimsonFx`, `firmamentFx`, `keyMoments`, `KeyMomentStage.blocking` and `FactionFxMarks`. No captions, visible Skip label, invented unit types, card faces, requests or backend changes. The icon button retains its accessible name.

**Public data limits.** Seethe aggregates losses across holders; no victim id per unit, so neutral sprites. Parasite names the victim's location, not the friendly infantry's original system. Nanomachines names the PDS planet in English rather than by id: match within the reported system, else use its centre. Repair facts name the affected systems, zones and units; a mixed-zone group sits centrally. No hand information is used. Xxekir's placement counts have no type breakdown; show sprites only when the resolved garrison proves it. Rin has a swap count, not paired old/new cards.

Splicer grants and Visionaria payments have no public correlation id. Attempt 2 below supersedes the initial Splicer pairing. Visionaria pairs payment and research in the same or immediately preceding entry in that turn. It uses the public research offer and a short feed catch-up grace for the payment-only branch; the owner gets a second plate only on the explicit gain note.

**QA and handoff.** `uv run pytest -q tests/test_signature_fx_guard.py tests/test_tickets.py`: 9 passed. App `tsc --noEmit -p tsconfig.app.json` and ticket ESLint passed. Vitest `--maxWorkers=2` after the restart and fixes: `KeyMomentStage.blocking.test.tsx` 13/13, remaining ticket paths excluding that file 752/752 (61 files), 765/765 total. `git diff --check` clean. No build, Playwright specs, whole suite, frame-time trace or further screenshots. No commit. The orchestrator should apply the three text sections below.

**Rough playback check, not a parity claim.** Headless Chromium, 2560×1440 viewport, Sundered at ×1 on `/dev/fx`: about 5 animation callbacks/s (18 refreshes during the observed scene), visibly low throughput in this environment. The first attempt blocked module loading; the next lacked the stopped API's sprites. For the usable check the browser loaded the worktree's static images/fonts directly (110 served, none missing); the API remained offline. The mark cleared at the end. No old-state run under the screenshot/performance budget. This does not establish a desktop GPU frame rate or parity with the previous drawings.

### Ready text — `docs/rules/R64.md`

Replace these §64.4 rows:

| Hero | Ability (assets) | Board effect |
|---|---|---|
| `jolnarhero` | Rin, the Master's Legacy — exchange non-upgrade technologies for others of the same colour | A gilled Hylar tank fills at home. Old plates sink and replacements settle into the same slots, one per swap (`labtank`, 5.2 s). |
| `empyreanhero` | Conservator Procyon — place frontier tokens, then explore where ships are present | Mist and a sigil receive each frontier token. Only an explored token disappears under folding wings and becomes a star chart (`voidwing`, `frontier` / `explore`, 7 s). |
| `xxchahero-te` | Xxekir Grom — place up to four PDS or mechs and ready their planets | Jade carapaces lock over the named planets. A ring grows for each placement, then the shells lift over the garrison (`carapace`, 4.8 s). |

Add in §64.5 under **Board moments use the same public fields**, separate from the generic `SIGNATURE_FX` component table:

**Resolved board events (T-0949, user decision 2026-12-25).** These eight use `ENCORE_BOARD_FX` and the signature queue, not a second run for a generic use note. They wait for combat and invasion to close. Full length is given below; Short and reduced motion are non-blocking, with no dim or Skip. Reduced motion holds the outcome still. Off suppresses the event. The stage shows no caption.

| Public trigger | Faction | Tier | Board effect |
|---|---|---|---|
| `sundered` | Crimson Rebellion | A | Intruders in the victim's colour cross the home boundary and shred into red static (4.1 s). |
| `ability_used` (Subatomic Splicer) + matching space-combat production | Crimson Rebellion | A | A breach over the reported home dock releases one representative ship per matched production fact (3.7 s regardless of quantity). A grant alone launches nothing. |
| `crimson_swap` (Ahk Ravin, agent) | Crimson Rebellion | A | The named ships trade systems along opposite arcs, trailed by degraded copies (4.2 s). |
| `icon_rally` | Last Bastion | A | A white iron standard rises over the destination spire. The newly produced ships rally from the source system (4.6 s). |
| `ability_used` (Neural Parasite, Obsidian) with `lost` | Obsidian | A | A filament reaches the rival infantry from a friendly shadow. Only an actual casualty collapses (3.6 s). |
| `obsidian_fx` / `obsidian_seethe` | Firmament | A | Threads lift the reported garrison off the named planet and let it sink into black tar (4.5 s). |
| `ability_used` (Nanomachines) | Ral Nel | A | Metal dust builds a PDS, seals fractures on the reported units or exchanges two face-down action cards, according to the choice (3.6 s). |
| `ability_used` (Visionaria Select) + research outcome | Deepwrought | A | Payment reaches the surfacing archive. Only actual research sends a crystal plate back; only a gain by the owner leaves a twin (5.2 s). |

### Ready text — `docs/ANIMATIONS_LORE.md`

**Counts.** 133 yes, 2 weak, 0 no. All 135 ids remain. No current `no` entries. The two remaining `weak` rows are the removed moments `moment:galvanize` and `moment:miniaturize` (T-0065). Replace the old worst-first lists with that summary. Keep each card/source cell; replace the remaining cells as follows:

| Id | Drawing | Fits | Why | Decision |
|---|---|---|---|---|
| `hero:jolnarhero` | Water rises through gills. Old plates sink and new ones take their slots. | yes | The aquatic Hylar breathe through flaring gills (`cardLore.ts`, Rin). | Done in T-0949. |
| `hero:empyreanhero` | Wings fold over explored tokens, leaving a star chart. | yes | The faceless Empyrean have great leathery wings (`factionLore.ts:695`). | Done in T-0949. |
| `hero:xxchahero-te` | Interlocking jade shells grow one ring per placement and lift from the garrisons. | yes | The Xxcha's own carapace protects their planets (`factionLore.ts`, Xxcha). | Done in T-0949. |
| `moment:sundered` | Intruders disintegrate at a torn red boundary. | yes | The exiles' home lies across a dimensional breach (`cardLore.ts`, Sundered). | Restored in T-0949. |
| `signature:technologies:subatomic` | A replacement ship emerges from the seam above the home dock. | yes | The duranium beam brings a hull across the breach (`cardLore.ts`, Subatomic Splicer). | Restored in T-0949. |
| `moment:mirrorswap` | Two ships cross on opposite arcs with fading red echoes. | yes | Ravin leaves degraded copies (`cardLore.ts:19`). | Restored in T-0949. |
| `moment:icon` | The produced squadron flies to the white iron standard on a spire. | yes | The standard bears the Bastion emblem above Ordinian's artillery dust (`cardLore.ts`, The Icon). | Restored in T-0949. |
| `signature:technologies:parasite-obs` | A dark filament reaches the rival soldier. A survivor stays upright. | yes | The officer's black veins spread out of the shadow (`cardLore.ts`, Neural Parasite). | Restored in T-0949. |
| `moment:seethe` | Threads release the planet's actual losses into bubbling tar. | yes | The puppeteer's strings and the Obsidian's black tar identify both sides of the plot (`factionLore.ts:126-145`). | Restored in T-0949. |
| `signature:technologies:nanomachines` | Silver dust assembles a battery, mends damaged units or exchanges card backs. | yes | Grey metal dust knits plating (`cardLore.ts`, Nanomachines). | Restored in T-0949. |
| `signature:breakthroughs:deepwroughtbt` | The submerged dome rises to accept payment. Etched plates appear only for technology gained. | yes | The Kieros lift crystal plates from Ikatena (`cardLore.ts`, Visionaria Select). | Restored in T-0949. |

### Ready text — `docs/ANIMATIONS_PLAN.md`

Replace the old `drop` list with: **2026-12-25, T-0949.** The user accepted all eleven drawings and restored the eight effects below, including Visionaria Select. This overrides earlier drop decisions for these eight only. In Sources use `ENCORE_BOARD_FX` instead of `ICON_BOARD_FX`.

For each listed card keep its Card line, tick the box, set `Now: ✅ DONE (T-0949)` and `Decision: keep (restored 2026-12-25)`. Replace `How it should look:` with the corresponding line:

- The Icon (`bastionbt`): The new squadron rallies to the white iron standard on the destination spire.
- Sundered: The home border tears intruding units into red static.
- Subatomic Splicer (`subatomic`): The confirmed replacement ship emerges through the breach over the home dock.
- Ahk Ravin (agent): The ships exchange positions with degraded red echoes in their wake.
- Visionaria Select (`deepwroughtbt`): The archive surfaces for payment. Send a plate only for research and keep a twin only for an owner gain.
- Neural Parasite (`parasite-obs`): A filament invades the rival infantry from a friendly shadow; a survivor remains standing.
- Seethe: Puppet strings lift the lost garrison and drop it into black tar.
- Nanomachines (`nanomachines`): Metal dust builds a PDS, mends units or exchanges face-down cards according to the choice.

The old totals predate T-0131 and already count its five as live. Of the original 86 animation entries, move only the three T-0054 entries back from Removed:

| Bucket | Count |
|---|---|
| Live animations (main game, original sheet) | 84 (31 signatures, 33 heroes, 4 tokens, 16 moments including the relic) |
| Removed | 2 (`galvanize`, `miniaturize` in T-0065) |
| Components on the sheet | 390 - 366 faction components + 24 relics; 86 with an animation (84 live + 2 removed), 6 ready for a drawing (T-0064), 304 without |

### Attempt 2

All eleven drawings remain. `KeyMoments/keyMoments.ts:537-644` groups Sundered losses by victim and system within each entry, consumes individual Splicer grants, ignores zero repairs and records the archive owner at extraction. `KeyMomentStage.tsx:763-802` prunes queued, parked and pending scenes against both the current cursor and retained entries, including a player undo that closes combat. Deleted legacy routes, captions and the redundant `useLastSaga.ts` rank. Saga titles use component names. `DevFxPage.catalog.ts:519` now supplies just the payer's home. `FactionFx.module.css`, `FactionFxMarks.tsx`, `HeroFxMarks.tsx`, `EmpyreanFxMarks.tsx` and `heroBoardFx.ts`: cheaper filters, bounded fleet strokes, shared card dimensions and corrected wing notes.

**Splicer evidence limit.** `activity.py:493-496,580,1649` exposes the tactical step and net gains, not a grant id or silent skip. Only consecutive grant notes and matching production orders within the same `SPACE_COMBAT` step and turn qualify. Each positive hull consumes one matching player/type grant; prior orders consume theirs first. Normal production, missing step, interrupted history, unmatched gains or a net-zero rebuild do not establish the outcome. For unambiguous coverage the engine would need a public **grant-consumed** fact on successful production with source `technologies:subatomic`, builder, dock position and actual unit counts, not another acceptance note. No engine changes here.

**QA.** `uv run pytest -q tests/test_signature_fx_guard.py tests/test_tickets.py` 9 passed. App `tsc --noEmit -p tsconfig.app.json` and ticket ESLint clean, including the final saga edit. Ticket Vitest `--maxWorkers=2`: 774/774 in 62 files. `git diff --check` clean. No build, Playwright, additional screenshots or frame-rate claim. No commit.

### Anti-vacuity

- In-memory Vitest source reversal, only the regression tests: **8 red**. Per-fact Sundered yielded five scenes instead of three groups and failed the StrictMode fleet check. Previous-entry Splicer omitted one of two types and accepted an ordinary order. Cursor-only undo left the payment, parked battle and playing branches alive. Zero repair produced a scene.
- Removing just `resolvedBoardMoments` from the handler table: **11 red** across The Icon, Ahk Ravin, Sundered, Splicer, Seethe, Parasite (two outcomes), Nanomachines and Visionaria (three outcomes). The extraction tests got empty results and the stage had no archive run.
- Unmodified production code, combined selection in `bastionFx.test.ts`, `crimsonFx.test.ts`, `firmamentFx.test.ts`, `keyMoments.test.ts` and `KeyMomentStage.blocking.test.tsx`: **16/16 green** (three tests shared by both red runs).

### Attempt 3

- `KeyMoments/keyMoments.ts`: supersedes Attempt 2's per-hull matching. Each positive unit fact consumes one matching player/type grant. Unmatched types are skipped independently. The combat-history limits still apply. Updated the caption comment.
- Timing follow-up: each matched fact now queues one 3.7 s scene, retaining the full count but drawing one representative hull. Separate orders can still consume separate grants of the same type.
- `keyMoments.ts` and `pages/home/SagaCard.tsx`: Sundered and Ahk Ravin show the Crimson icon without naming the affected player. The map still gets the original player. `KeyMomentStage.tsx` releases only the parked prefix it saw.
- `FactionFxMarks.tsx` and `DevFxPage.catalog.ts`: Seethe uses neutral pieces in both gallery and game. Sundered and Seethe each draw at most eight casualties, reserving room for different types before duplicates (`FactionFxMarks.test.tsx`). No new art, text, timing or engine changes.
- QA: `npx tsc --noEmit -p tsconfig.app.json` and ESLint on all nine touched frontend files passed. `npx vitest --run --maxWorkers=2` on KeyMoments, map layers, DevFxPage, SagaCard and useLastSaga: **648/648 passed in 53 files**. No build, Playwright, screenshots or backend checks this round. No open decision or commit.
- Follow-up QA: app typecheck and ESLint on `keyMoments.ts` and `crimsonFx.test.ts` passed. Two-worker Vitest on KeyMoments and `FactionFxMarks.test.tsx`: **445/445 passed in 27 files**, including two same-type grants and two single-ship orders.

### Anti-vacuity

Ran only the five new attribution and production regressions against the untouched Attempt 2 implementation before applying the fixes. **5/5 red**: `crimsonFx.test.ts` got no hulls for both a two-cruiser fact and a partially matched order; `keyMomentCaption.test.ts` got “Ann” for both marks; `SagaCard.test.tsx` got two Sol icons. **5/5 green** in the scoped run above. No temporary production edits or worktree rollback needed.

Timing follow-up: the two updated grouped cases failed before the change (two cruiser scenes and six fighter scenes), then passed with one scene each and the original counts intact.
