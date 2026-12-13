# Agent playtest (T-0345), 2026-12-13

HEAD commit `1fcabbae`. Harness: `npm run e2e:playtest` + `scripts/playtest_sheets.py`.
The previous run is kept as `fuzz_reports/playtest/*_2026-12-12`. Shot paths below are
relative to `fuzz_reports/playtest/`.

## Run facts

| game | shots | last seq | end reason | wall time | console errors |
|---|---|---|---|---|---|
| official-4p | 835 | 940 | winner p2 (game over) | 44.3 min | 4 (3x 404 production_bg.jpg, 1x 422 reaction-pause/release) |
| official-6p | 758 | 881 | winner p5 Arborec, round limit/no objectives, 3-3 VP tie broken by initiative | 46.4 min | 6 (5x 404, 1x 422 release) |
| pax-3p | 698 | 752 | winner p3, end_reason round_limit | 34.0 min | 9 (2x 404, 7x 422 `/bot/action-card/held/release` "The response window is still open") |
| pax-6p | 801 | 874 | winner p6 Sardakk Norr (2 VP), objective deck ran out in round 9 | 52.5 min | 7 (1x 404, 6x 422 release) |

Total 3.0 h, 0 stalls (no STALL.json), 518 contact sheets.

Notes: the bots were nearly passive in official-6p (no combat; 5 tactical actions in
9 rounds per the Opus verification), and the agenda phase was not reached in
official-4p, official-6p and pax-3p.

## Method

28 Muse Ember workers (~17-20 sheets each) read every sheet and returned finding rows
plus the sheets they judged clean. One Opus worker per game verified every Ember row
against the full-size shot and re-read a random clean sample. Raw Ember rows are in
`fuzz_reports/playtest/ember_findings.md`; the per-game Opus verifications are
`opus_official-4p.md`, `opus_official-6p.md`, `opus_pax-3p.md` and `opus_pax-6p.md` in
the same folder.

## Ember rates

Hit = confirmed/reported (strict, partials not counted); miss = clean-sample sheets
with a real miss / sampled. Most misses are recurrences of defects Ember reported
elsewhere.

| game | strict hit | miss |
|---|---|---|
| official-4p | 12/28 (43%) | 6/14 |
| official-6p | 17/37 (46%) | 4/14 |
| pax-3p | 20/44 (45%) | 1/13 new instances (6/13 incl. recurrences) |
| pax-6p | 10/17 checked (59%) | 5/13 |

Overall strict hit 59/126 = 47%.

## Confirmed findings (deduplicated across games)

### Window stacking and overlap

| id | game / seqs | shot | finding | component | fix hint |
|---|---|---|---|---|---|
| PT-01 | official-4p 60,233,308,329,370; pax-3p notes it stays by design until X | `fuzz_reports/playtest/official-4p/000308.png` | Reveal banner ("X REVEALED 1 CARD", CardRevealBanner) layered above all decision windows (z 3100), no auto-collapse; covers Status/Diplomacy/tech/strategy windows | `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.tsx:117`; `Notifications/NotificationArea.module.css:11` | Collapse to a chip after a few seconds or when a decision window opens (design follow-up: pax-3p stays by design until X at `CardRevealBanner.tsx:111-116`) |
| PT-02 | official-4p 85,118,158,561,644 | `fuzz_reports/playtest/official-4p/000644.png` | Reaction banner covers the reveal banner title and its close X | `frontend/src/domains/game-shell/components/Notifications/NotificationArea.module.css:27-29` | Offset the reveal banner by `--banner-slot-h` always |
| PT-03 | official-4p 516,913 and 917-920; pax-6p 160-161 | `fuzz_reports/playtest/official-4p/000516.png` | A strategy primary/secondary window opens over an unfinished Exploration or relic scene ("Done exploring" / "Draw Cultural" / relic OK hidden) | `StrategyPrimaryStepModal.tsx:100` over `exploration/ExplorationOverlay.tsx:345`; `relics/RelicRevealScene.tsx:144`; pax-6p `SecondaryDecisionModal.tsx:303` | Hold/queue the strategy window until the same player's exploration or relic scene is finished; one decision window at a time |
| PT-04 | official-4p 158,233,329,370,733; official-6p 133,321,523,720,813; pax-3p most action shots | `fuzz_reports/playtest/official-4p/000370.png` | Own strategy-card tray/slot under the hand dock or sliced by the strategy table backdrop ("AYED", fragments) | `TurnControls/TurnControls.tsx:440` (`.cardZone`, `TurnControls.module.css:17`); official-6p `StrategyCardTable/StrategyCardTable.tsx:126` | Move the zone clear of the dock; hide the slot while the strategy table is up |
| PT-05 | official-4p 233,308,644,768; official-6p every frame; pax-3p 168,454,470,686,721 | `fuzz_reports/playtest/official-4p/000644.png` | "Your cards" chip covers the turn/phase panel title and last row | `FloatingMapToolbar/FloatingMapToolbar.tsx:105` (official-6p `:101`, `.module.css:56`) | Reserve the chip height / stack the chip below the panel |
| PT-06 | official-4p 599,807; pax-3p 34-36,310,339-342 | `fuzz_reports/playtest/official-4p/000807.png` | Dice table-roll result toast covers hand cards | `dice/TableRollWatcher.tsx:113`; pax-3p `dice/TableRoll.module.css:5` (`TableRollWatcher.tsx:111`) | Anchor above the dock / offset by `--hand-dock-clear` |
| PT-07 | official-4p 753; official-6p 206,299,301,391,593,695,744; pax-3p 229,454,515,683 | `fuzz_reports/playtest/official-4p/000753.png` | Hand-limit hint/toast over decision window bottom row / Confirm | `BottomHandDock/BottomHandDock.tsx:567` (official-6p `:564`, `.module.css:530`) | Reserved slot for the hint; put it in the dock header |
| PT-14 | pax-3p 48,276-277,526-528 | `fuzz_reports/playtest/pax-3p/000048.png` | Construction primary window covers the planets it asks to click | `strategy/cards/Construction.tsx:282` | Dock the window away from the top seat or auto-pan the map |

### Clipped, cut-off and placeholder content

| id | game / seqs | shot | finding | component | fix hint |
|---|---|---|---|---|---|
| PT-08 | official-6p 391,593,695,816 | `fuzz_reports/playtest/official-6p/000391.png` | 9+ hand cards: last card runs under the strategy-card slot, no scroll cue | `BottomHandDock/BottomHandDock.module.css` | End the dock at the slot edge and add a scroll cue |
| PT-09 | official-4p 158,176,268,496,561 | `fuzz_reports/playtest/official-4p/000158.png` | Empty "Loading..." strategy primary window for >=2 s (low; other workers saw it only as a 400 ms frame) | `StrategyPrimaryStepModal.tsx:89-92` | Show the card header while loading |
| PT-10 | official-6p 80,182,452-483,570,762 | `fuzz_reports/playtest/official-6p/000182.png` | Collapsed phase pill cuts the faction name with room to spare (minor) | not located | Use the pill width when there is room |
| PT-13 | pax-3p 152; pax-6p Ember rows unverified (191-192, 462-463) | `fuzz_reports/playtest/pax-3p/000152.png` | Technology overlay text cut: Visionaria Select breakthrough text, UNIT UPGRADES row | `technology/TechnologyOverlay.tsx:1071` | Scroll or clamp with a more-below cue |

### Raw ids and missing information

| id | game / seqs | shot | finding | component | fix hint |
|---|---|---|---|---|---|
| PT-11 | pax-3p 229,454,545-550; pax-6p 213-215,297-303,589,681-695,780-792 | `fuzz_reports/playtest/pax-3p/000454.png` | "Largest fleet: 2 in 101" shows raw positions instead of system names | `StatusPhasePanel/StatusPhasePanel.tsx:253` (fallback `map/components/FleetPoolWarning.tsx:150`) | Pass `systemName` via `systemDisplayName` (`entities/lookup/systems.ts:17`) |
| PT-12 | pax-3p 132-133,200-201,260,513,699 | `fuzz_reports/playtest/pax-3p/000260.png` | Raw colour ids "LGY"/"GRN" as Politics seat tags and Trade chip captions | `strategy/cards/Politics.tsx:122`; `strategy/PlayerChip.tsx:59` | Map colour id to display name or drop it |
| PT-18 | pax-6p 165-874 | `fuzz_reports/playtest/pax-6p/000874.png` | Attach exploration reveal (Dyson Sphere) never names the planet | `ActivityPanel/CardRevealBanner.tsx:33-47` | Carry the target planet in the `card_revealed` fact |

### Text that contradicts the state

| id | game / seqs | shot | finding | component | fix hint |
|---|---|---|---|---|---|
| PT-15 | pax-6p 276,291,558,675,772,874 | `fuzz_reports/playtest/pax-6p/000874.png` | PAX public objectives show the OFFICIAL card text next to correct PAX thresholds (Imperial + Status windows skip PAX-aware getPublicObjective) | `strategy/cards/Imperial.tsx:26`; `StatusPhasePanel/StatusPhasePanel.tsx:64` (skip PAX-aware `getPublicObjective`, `entities/lookup/publicObjectives.ts:7`) | Use `getPublicObjective` in both windows |
| PT-16 | pax-6p 48,156,160,322,514-518,714-718 | `fuzz_reports/playtest/pax-6p/000160.png` | Reaction banner names the follower as having "played" the strategy card | `src/core/reaction_pause.py:239`; `src/core/strategic_action.py:941` | Report the card owner for a secondary, or say "X follows <card>" |
| PT-17 | pax-6p 85-88 | `fuzz_reports/playtest/pax-6p/000085.png` | Tactical panel shows "Your fleet has arrived" and "No ships can reach this system" together | `game-shell/components/MovementStepPanel.tsx:169` (`tacticalSteps.ts:91-92`) | Hide the no-sources hint after the move |
| PT-19 | pax-6p 874__end | `fuzz_reports/playtest/pax-6p/000874__end.png` | End by objectives running out: hint says the VP goal was reached; Game over line gives no reason | `tutorial/coachHint.ts:113`; `StatusPhasePanel/StatusPhasePanel.tsx:192` | Reuse the `VictoryScreen.tsx:83-96` end-reason wording |
| PT-20 | pax-6p 418,320,513 | `fuzz_reports/playtest/pax-6p/000418.png` | Leadership hint "You gain 3 command tokens" ignores the reinforcement cap | `strategy/cards/Leadership.tsx:92` | Say "up to N, limited by reinforcements" |

### Console / request errors

| id | game / seqs | shot | finding | component | fix hint |
|---|---|---|---|---|---|
| PT-21 | all 4 games: pax-6p 418,519,537,557,624,626; official-4p 138; official-6p 155; pax-3p 7x held/release | `fuzz_reports/playtest/pax-6p/000418.png` | Automatic reaction-pause release races the backend and gets 422 ("The response window is still open" / "Nobody is waiting") | `BottomHandDock/ReactionPauseBanner.tsx:50`; `src/core/reaction_pause.py:649` | Skip the release if the pause key changed, or return OK instead of 422 |

## Mapped to existing WINDOWS_VERIFY groups (not counted)

These recurrences belong to the open groups in `docs/audit/2026-12-13/WINDOWS_VERIFY.md`
(gate row E) and are not counted in the 21 above.

- **A** (held-play/reaction banner taller than the battle header covers the "Round"
  title and step tracker): pax-3p seq 432.
- **C** (floating window taller than the free space overflows upward over the nav bar):
  official-4p seq 733 (Imperial window over nav, no Done); official-6p seq 816
  (Politics primary covers the hand-dock header, a variant of C).
- **E** (Decisions column at its 240 px floor: cards cut under the sticky footer, no
  cue): pax-3p seq 94.
- **G** (names cut: hand/mini cards break mid-word, battle unit tags and Politics seat
  ellipsized): official-4p seqs 370,753; official-6p seqs 346,744,816; pax-3p seqs
  20,260,515,552,699,721.
- **J** (production unit card: "max +N" badge over long names): official-4p seqs
  186,384; official-6p seqs 49,166,484; pax-3p seq 46.
- **K** (status window fixed height, content cut without a scroll cue; Confirm sliced):
  official-6p seqs 114,206,593,695,706,878; pax-6p recurrences (e.g. seqs 213,297).

## Rejected findings

- Keleres Ship gain 1 of 2 = reinforcement cap, correct (`src/core/exploration_frontier.py:93`).
- "[0,0,0]" = real L1Z1X names.
- Jol-Nar 9 cards legal (PAX Neural Motivator +2).
- Sardakk winner correct (objective deck ran out).
- End screens with no winner = harness shot too early (see harness fixes).
- Combat-start see-through / tech overlay fade = entry animations.
- Planet tooltips = parked mouse (harness artifact).
- Bottom-left dial = part of the map.
- Status window behind dock (pax-3p) = window already clears the dock (subtracts `--hand-dock-clear`).
- Fracture/Gravity Rift toast "stuck" = 7 s lifetime vs fast bots.
- production_bg.jpg 404 = expected missing graphics (graphics live outside the repo).

## Harness artifacts and harness fixes for the director

- The end shot waits 1.2 s (`playtest.playtest.ts:395`); the winner line appears at
  ~1.6 s, VP at ~2.1 s and the Continue button at ~3.0 s. The end shot should wait for
  the Continue button (or ~4.5 s).
- The 400 ms settle (`playtest.playtest.ts:42`) catches fade-in/entry-animation frames
  (combat-start ghosts, tech overlay see-through, brief "Loading..." frames).
- The mouse is left parked on the map after clicks, so planet tooltips hang over
  later shots.
- The sidecar is read after the screenshot (`playtest.playtest.ts:324-330`), so it can
  be one step ahead of the frame (active seat / winner).
- The viewer follows the active seat in local mode and never closes popups (the reveal
  banner, "Done exploring", relic OK), which inflates the reveal-banner findings above.

## Open question

- official-6p seqs 474 and 647: the left panel says "decide on pending offers" with no
  offers window on screen; cause not traced.

## Stalls and console errors

Stalls: none (no STALL.json in any game).

Console errors, grouped (see also PT-21):

- 404 `production_bg.jpg` (expected missing graphics): official-4p 3x, official-6p 5x,
  pax-3p 2x, pax-6p 1x.
- 422 reaction-pause / held release racing the backend (PT-21): official-4p 1x,
  official-6p 1x, pax-3p 7x (`/bot/action-card/held/release`, "The response window is
  still open"), pax-6p 6x.

Confirmed open findings: 21 (PT-01..PT-21).
