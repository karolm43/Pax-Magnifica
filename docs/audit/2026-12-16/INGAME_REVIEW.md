# In-game UI review - game table outside the decision windows (T-0632)

Verdicts by the orchestrator (Opus). Each row describes the PROBLEM only; the designer (GPT-6.3 Astra) has full
authority over the fix (user decision 2026-12-16). Shot paths are relative to `fuzz_reports/` (git-ignored).

## Run facts

- Commit: `91b7fdf0` (after T-0607, T-0643).
- Step 1 (game table): `npm run e2e:playtest`, `PLAYTEST_MINUTES=25`.
  - `playtest/official-4p/`: 292 shots (seed 340401, 4 players, rounds 1-7, phases ACTION 215 / STATUS 25 /
    STRATEGY 16 / AGENDA 10), 1920x1080 plus every 10th at 1366x768 (`*__1366.png`).
  - `playtest/pax-3p/`: 237 shots (PAX 1.0, 3 players, rounds 1-7; no agenda phase reached). The first pax run was
    cut at 2.6 min when the Vite watcher crashed on a file copied into `public/` (kept as
    `playtest_pax3p_aborted/`); the second run completed.
  - Old 2026-12-13 shots kept as `playtest_2026-12-13/`.
  - Console: 10 shots carry `404 Not Found` resource errors (missing art outside the repo - expected, no finding).
- Representative shots read: official `000350` (action, tactical movement), `000338__1366` (action, Warfare
  primary), `000403` (strategy pick), `000399` (status tokens), `000692` + `000604__1366` (Galactic Council);
  pax `000308` (action), `000131` (reaction window), `000465__1366` (action, reaction window).
- Step 2 (overlays the bots never open): see `## Overlays`.

## Findings

| ID | Surface | Width | What the eye sees (shot) | Hard constraint broken | Likely files | Owner |
|---|---|---|---|---|---|---|
| IG-01 | Notifications | 1366, 1920 | The "Revealed: <card>" chip sits on top of the northernmost home system and hides its faction name and part of the VP disc (`official-4p/000350.png`, `000403.png`, `pax-3p/000465__1366.png`). | - | `game-shell/components/Notifications/**` | NEW |
| IG-02 | ResourceBar | 1366, 1920 | Second row resource chips are a run of bare numbers and glyphs (`0/6`, `1/2`, `8T 3F 0S ?`, `?` chips) with no readable labels; a first-time player cannot tell what each counts (`official-4p/000350.png`). | - | `game-shell/components/ResourceBar/**` | NEW |
| IG-03 | ResourceBar | 1366 | At 1366 the chips after the command-token group silently disappear (one leaf icon left of the fighter / infantry / mech group); no overflow cue (`pax-3p/000465__1366.png` vs `000308.png`). | (f) content jumps between widths | `ResourceBar/**` | NEW |
| IG-04 | Top bar | 1920 | Header row carries the tactical step trail (`1. Activation / 2. Movement / Move ships / Space cannon offense / ...`), phase chips, Live, GOD MODE, RULES, BUG - crowded (`official-4p/000350.png`). | - | `layout/SiteHeader.tsx` | covered by T-0635 |
| IG-05 | Own strategy cards on the table | 1366, 1920 | The player's played strategy cards float bottom-right over the map with a large green "PLAYED" stamp; they overlap the map, the hand dock edge and each other, and their text is cut by the stamp (`official-4p/000350.png`, `000399.png`, `000338__1366.png`). | text covered | `StrategyCardTable/**`, HUD zone | covered by T-0636 |
| IG-06 | SecretHand / "Your cards" summary | 1366, 1920 | A separate "YOUR CARDS - 7 actions - 1 secret - 6 notes" panel floats over the map above the turn panel while the hand dock already shows the same action cards; at 1366 it covers the eastern home system (`pax-3p/000465__1366.png`). | same object = same component (two surfaces for the hand) | `SecretHand/**`, `BottomHandDock/**` | covered by T-0636 (bottom HUD zone) - director to confirm |
| IG-07 | TurnControls panel | 1366, 1920 | Turn panel header wraps "ACTION / PHASE" and the faction name over 3-4 lines in a narrow column (`official-4p/000338__1366.png`, `pax-3p/000308.png`). | - | `TurnControls/**` | covered by T-0634 / T-0636 |
| IG-08 | Hand dock card names | 1366 | Card names are cut mid-word without an ellipsis ("Technolog", "Archaeolo", "Maneuveri", "Assassina Represent") and the timing line ends in "AFT..." (`official-4p/000338__1366.png`, `pax-3p/000465__1366.png`). | text cut | `BottomHandDock/**` (card face) | covered by T-0590 - director to confirm, else NEW |
| IG-09 | Hand dock vs left sidebar | 1366 | The hand dock covers the bottom of the left sidebar ("What now?" text and its buttons are cut) (`official-4p/000338__1366.png`, `pax-3p/000465__1366.png`). | text covered | `BottomHandDock/**` | covered by T-0572 |
| IG-10 | Map default fit | 1366, 1920 | At the default 40 % zoom the south of the map runs under the hand dock and the strategy cards; the map is not fitted to the free area between sidebar, turn panel and dock (`official-4p/000350.png`, `pax-3p/000308.png`). | - | `map/**` (initial fit), `PannableMapView.tsx` | NEW |
| IG-11 | Objectives on the table | 1920 | The public objective disc ("Spend 5 resources ...") sits at the bottom-left of the map, half below the screen edge, its text far below 12 px (`pax-3p/000308.png`, `official-4p/000350.png`). | 12 px floor; content cut | `objectives/**`, map table layout | NEW |
| IG-12 | Laws / Effects hexes | 1366, 1920 | "LAWS - No laws in play" and "EFFECTS - None in play" placeholder hexes float beside the map; their text is ~8 px and at 1366 the Laws hex is under the hand dock (`pax-3p/000308.png`, `official-4p/000338__1366.png`). | 12 px floor | `map/**` (table hexes) | NEW |
| IG-13 | Strategy card table | 1920 | Strategy phase: a translucent band puts the pick chips over the map, map labels (`318`, `302`, `303`) show through between chips and cards; the fanned card faces have ability text below 12 px and the rotated faction labels overlap the card tops (`official-4p/000403.png`). | 12 px floor | `StrategyCardTable/**`, `UnpickedSCs/**` | NEW |
| IG-14 | Status phase tokens | 1920 | The status window is centred but its content uses the left half only; the right half is empty (`official-4p/000399.png`). | (f) balanced layout | `StatusPhasePanel/**` | covered by T-0570 |
| IG-15 | Left sidebar - reaction notice | 1366, 1920 | "REACTION WINDOW / REMAINING IN QUEUE: 1 / DECIDE ON THE PENDING OFFERS IN THE OFFERS WINDOW." is set in letter-spaced caps like a section label, so the instruction reads as a heading and is hard to read (`pax-3p/000131.png`, `000465__1366.png`). | - | `navigation/**` or `PhaseNoticePanel/**` | NEW |
| IG-16 | Galactic Council vs top bar | 1366, 1920 | The council scene takes the whole viewport; the game top bar is gone (`official-4p/000692.png`, `000604__1366.png`). The 1920 agenda card is a tilted 3D card with text far below 12 px. | top bar never covered; 12 px floor | `agenda/**` | covered by T-0568 |
| IG-17 | Map toolbar badges | 1920 | The `99+` and `6` badges on the top-right map toolbar overlap the neighbouring icons (`official-4p/000350.png`). | - | `FloatingMapToolbar/**` | covered by T-0586 |

## Overlays

Step 2: 20 shots in `fuzz_reports/ingame_review/<surface>__{1920,1366}.png`, taken by a builder on an isolated
backend :8200 / Vite :5473 from copied saves (`midgame_action_r2.db`, 6 players, round 2 action, PAX on;
`research_primary.db` for the technology overlay). No console errors, no failed requests.

| ID | Surface | Width | What the eye sees (shot) | Hard constraint broken | Likely files | Owner |
|---|---|---|---|---|---|---|
| IG-18 | Secret hand ("Your cards" panel) | 1920 | The opened hand panel sits under the floating map toolbar: the zoom / lens buttons cover its header and close button (Playwright could not click "Close panel"); most of the tall panel is empty below one card, and the "YOUR CARDS" chip stays visible under it - two hand surfaces at once (`ingame_review/secret_hand__1920.png`). | control covered; same object = same component | `SecretHand/**`, `FloatingMapToolbar/**` | NEW (relates to IG-06 / T-0636) |
| IG-19 | Keyboard shortcuts modal | 1366 | The modal starts at the very top and covers the top bar; its last rows run below the viewport with no scroll cue (`ingame_review/keyboard_shortcuts__1366.png`). | top bar never covered; content cut | `KeyboardShortcutsModal/**` | NEW |
| IG-20 | Player board (faction sheet) | 1920 | The bottom "Technologies" and "Strategy card" rows are cut by the screen edge (the Diplomacy card shows only its title); the board does not fit or cue a scroll (`ingame_review/player_board__1920.png`). | content cut | `domains/player/**` (PlayerTab board) | NEW |
| IG-21 | Objectives - VP track | 1366 | All six faction badges at 0 VP pile into one cluster that covers the "0" and "1" marks of the track (`ingame_review/objectives__1366.png`). | text covered | `domains/objectives/**` (VP track) | NEW |
| IG-22 | Chat | 1366 | The chat panel opens over the left sidebar and hides the turn order rows; its right edge touches the hand dock (`ingame_review/chat__1366.png`). | text covered | `domains/chat/**` | NEW |

No finding: technology overlay (`technology__{1366,1920}`; owned by T-0631 for the shell), chronicle, in-game
settings, board search, card pool / General tab (`chronicle__*`, `settings__*`, `search__*`, `card_pool__*`).

## Patterns

Seen on 3+ surfaces - input for T-0633 (the designer's in-game style spec):

1. **Text below the 12 px floor on game-table art**: objective disc, Laws / Effects hexes, fanned strategy cards,
   the 3D agenda card, tile labels (IG-11, IG-12, IG-13, IG-16).
2. **Floating panels compete for the same corners**: Revealed chip, "Your cards", own strategy cards, turn panel
   and hand dock all overlap the map or each other; there is no reserved HUD zone (IG-01, IG-05, IG-06, IG-09, IG-10,
   IG-18, IG-22).
6. **Full-height overlays ignore the top bar or the viewport bottom**: council scene, shortcuts modal, player board
   (IG-16, IG-19, IG-20).

Totals: 22 findings - 13 `NEW` (IG-01, 02, 03, 10, 11, 12, 13, 15, 18, 19, 20, 21, 22), 9 covered by open tickets
(IG-04 T-0635, IG-05 / IG-06 T-0636, IG-07 T-0634 / T-0636, IG-08 T-0590, IG-09 T-0572, IG-14 T-0570, IG-16 T-0568,
IG-17 T-0586).
3. **Cramped narrow columns that wrap or cut labels**: turn panel header, hand card names, resource chips (IG-02,
   IG-07, IG-08).
4. **Labels styled as headings**: letter-spaced caps used for instructions and statuses, not only section titles
   (IG-15, turn panel "ACTION PHASE", sidebar "WAITING / ACTIVE").
5. **1366 drops or covers content without a cue** (IG-03, IG-08, IG-09, IG-12).
