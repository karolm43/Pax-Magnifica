# Night audit summary - official TI4 + PAX (2026-12-09)

One page for the user: what was verified, what is broken and what nobody reached, instead of
eight separate reports. Written only from the reports in this folder (T-0259); every number below
is copied from one of them and the source column names the report and its section.

**How to read it.** *Verified* = checked and working. *Broken* = checked and failed. *Not reached* =
no run covered it yet. A finding is never a fix: no game code was changed during the night.

## Matrix

| Area | Official | PAX | Source |
|---|---|---|---|
| Components | ok 576<br>untested 164<br>broken 29<br>(899 rows) | ok 565<br>untested 184<br>broken 32<br>(916 rows) | `COMPLIANCE_OFFICIAL.md`, `COMPLIANCE_PAX.md` - Summary |
| Action cards | waits 37<br>holder-gated 66<br>rewind 37<br>slips 2<br>unreachable 0<br>(142 cards) | waits 35<br>holder-gated 66<br>rewind 39<br>slips 2<br>unreachable 0<br>(142 cards) | `ACTION_CARD_WINDOWS.md` - Counts |
| Decision windows | checked 464 saved games<br>failed 231 of 245 key entries had at least one finding<br>never seen `pendingOffers=deal`, `pendingOffers=pools` | same sweep: the report aggregates the official, flows and PAX indexes | `WINDOWS.md` - Run, Findings, Decision kinds no snapshot reached |
| Random games | games 80<br>failures 8<br>stalls 7 (6 hit-assignment, 1 mandatory offer); 1 elimination invariant | games 96<br>failures 6<br>stalls 2 (strategy pick, agenda COUNTED); 3 commodity invariants, 1 token invariant | `FUZZ_OFFICIAL.md`, `FUZZ_PAX.md` - Run and Findings |
| Full greedy games | finished 6<br>failed 0<br>(official, 6 players, base seed 1) | not started | `GREEDY_GAMES.md` - Run |

Notes on the matrix:

- `WINDOWS.md` is used as it is: T-0256 is `in-progress` and its final verification run was still
  going when this summary was written. Its numbers are the ones in the file at that moment. The
  464 saves are the three indexes: official 187, flows 100, PAX 177 (`WINDOWS.md` - Run). The
  gallery is `fuzz_reports/windows/shots/index.html` (git-ignored).
- The full-game area is only partly covered. `GREEDY_GAMES.md` is `blocked`, cut by user decision:
  only 6 official 6-player matches finished (all with a real winner at 10 VP), no PAX game, no
  3/4-player game and no faction rotation was run.
- The component rows show only the three severity buckets. The reports also list via-unit 8
  official / 9 PAX, inline 82 / 86, off-deck 13 / 13, no-effect 5 / 5 and no-text 22 / 22
  (`COMPLIANCE_*.md` - Summary).
- Random fuzz component reach: 484 of 745 implemented effects fired on official and 483 of 745 on
  PAX; the never-fired lists are in `FUZZ_OFFICIAL.md` and `FUZZ_PAX.md` - Components.
- The "5 mech in play" failure of the official fuzz's attempt 1 was a harness artefact, fixed in
  attempt 2 (`FUZZ_OFFICIAL.md` - Harness corrections). It is not a game bug and is not listed
  below; the residual engine question it left is finding 8.

## Top 15 findings, by player impact

Ranked the way the ticket asks: game stalls and crashes first, then lost components and illegal
state, then cards a human cannot play, then broken windows, then untested. Each line names the
report and section it comes from.

1. **Hit-assignment window deadlocks when a relic grants Sustain Damage** - 6 of 80 official
   games (seeds 5, 8, 12, 40, 53 and 13, the last in Space Cannon). The planner ignores a granted
   Sustain Damage, so it demands 2 hits for one ship, generates no legal plan, and the game stalls
   in `COMBAT_ASSIGN_HITS`. (`FUZZ_OFFICIAL.md` - Findings 1)
2. **A mandatory Rearmament Agreement offer deadlocks on Eidolon Maximum** - 1 of 80 (seed
   65/mixed, round 7). The agenda opens a mandatory "place 1 mech" offer for Naaz-Rokha, whose mech
   placement is forbidden by Eidolon Maximum; every answer is rejected and declining is refused.
   (`FUZZ_OFFICIAL.md` - Findings 3)
3. **Strategy-pick stall with one strategy card left** - 1 of 96 PAX games (seed 4/agenda, 731
   steps, round 4). p4 holds one card, card 3 is still unpicked, the bot generates no candidate and
   the game stops. (`FUZZ_PAX.md` - Findings 3)
4. **Agenda COUNTED stall: the speaker cannot confirm** - 1 of 96 PAX games (seed 32/agenda, 1349
   steps, round 8). The vote is counted but the only offered `agenda_confirm` is rejected with "Not
   enough command tokens in your reinforcements" while the speaker has 6 there. (`FUZZ_PAX.md` -
   Findings 4)
5. **Elimination leaves the turn and the windows on the removed player** - 1 of 80 official games
   (seed 15/random, step 290). After p3 (Naaz) is eliminated, `active_player_id` and the
   winning-combat reaction window still name p3; the invariant `active player 'p3' is not a
   player` fires. (`FUZZ_OFFICIAL.md` - Findings 2)
6. **Commodity value can fall below held commodities** - 3 of 96 PAX games (seeds 16/mixed,
   60/agenda, 78/random). The effective value drops after a pin or modifier changes, nothing caps
   what the player already holds, and the state becomes illegal (`p5.commodities 5 > value 3`).
   (`FUZZ_PAX.md` - Findings 1)
7. **Command tokens disappear from the pools** - 1 of 96 PAX games (seed 45/combat, step 434). p3
   has 14 tokens against the 16 the game started with, none on systems or in a foreign fleet pool;
   two are unaccounted for. (`FUZZ_PAX.md` - Findings 2)
8. **Residual Iconoclast question: mandatory offers are not re-checked** - not an observed
   failure. `_drop_stale_offers` skips mandatory offers, `accept_offer` re-validates the form
   inputs but not the hook condition, and `naalu.iconoclast` places the mech without a supply
   check. If two mandatory offers of the same WHEN window are reachable in a real game, the same
   over-supply state is reachable without the harness. (`FUZZ_OFFICIAL.md` - Harness corrections;
   T-0252 Result - Attempt 2)
9. **19 of 20 galactic events have no engine effect** (both content sets; the 20th is `ok`).
   A player can be dealt these cards and nothing happens. (`COMPLIANCE_OFFICIAL.md` /
   `COMPLIANCE_PAX.md` - Broken, galactic_events)
10. **Two action cards per set are slips: `abs` and `stability`.** Another player's next legal move
    closes the window across a deck change (`abs`) or a phase/round change (`stability`), so HOLD
    cannot recover it. Both are playable in the window itself. (`ACTION_CARD_WINDOWS.md` - Slips)
11. **Many combat-window cards can only be caught while the window is open.** Hold-rewind is the
    only cover and a die roll on the way back blocks it: `bunker`, `emergency`, `f_prototype`,
    `fire_team`, `ghost_squad`, `mb1`-`mb4`, `parley`, `reveal_prototype`, `s_retreat1`-`s_retreat4`
    and `waylay`, the same cards in both sets. (`ACTION_CARD_WINDOWS.md` - Rewind blocked by a die
    roll)
12. **A covering element sits over the primary action** - 9 screens, all at 1366x768: the
    collapsed "Decisions" pill over the reaction/Sabotage banner buttons (7), the action-phase
    header and a map route over one window, and a `div` over the status window's primary action.
    (`WINDOWS.md` - Findings 6)
13. **Text under 12 px in every kind of window** - 1,246 windows, 870 of 928 screens; most
    secondary text is 10-11.7 px. A design-system font-scale question, not a per-window bug.
    (`WINDOWS.md` - Findings 1)
14. **The strategy-primary window is a dialog with no accessible name** - 136 screens. `AppModal`
    is opened without a title, so a screen reader announces only "dialog" even though the card
    header inside is visible. (`WINDOWS.md` - Findings 2)
15. **Clipped text in 107 windows** - technology/faction names truncated in their chips (33), rule
    texts cut at 35 px in the unnamed strategy dialog (20), hand-card hints and combat headers cut
    at 13-19 px. (`WINDOWS.md` - Findings 5)

## Not covered by this audit

- Whether each effect does *exactly* what the text says in every edge case: that is the rulings tests and the
  base + PoK + Thunder's Edge rulings audit the user runs in another chat. Tonight checks that an effect exists,
  reaches the player and does not break the game.
- Taste: automatic checks catch off-screen, covered, clipped or tiny text; "ugly" or "confusing" needs a human
  look at the gallery.
- Two real humans on two machines over the network: only the existing `network-game` e2e spec.
- Screens that are not decision windows (menu, lobby, setup, library, overlays): only the existing e2e specs.