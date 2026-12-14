# Human playtest checklist (release gate row F)

One page for the user's real networked game. Gate row F ("Human playtest") reads the `playtest`
entry in `docs/audit/gate_manual.json`, which points here and stays `not run` until the playtest
happens and the user reports back. After the game, the director updates that entry with the date,
the report path and the number of open findings.

Every moment below names what you should see. Anything else is a finding: file it with the in-game
Bug button (last section) and write down what you expected, your seat/faction, and the round/phase.

## Setup

1. **Restart the backend before playing.** New `GameState` fields landed in T-0484/T-0486
   (block 78), and new state fields/routes only take effect after a restart. Old saves must still
   load — loading one is check 8 below.
2. **Start the game:** `start.cmd` (backend :8000 + frontend :5173); add `--network` for a
   networked game, so friends join by invite link on LAN/ZeroTier (`src/api/__main__.py`, R44 44.2a).
3. **3–4 players including bots** (humans + bots in one lobby; solo vs bots is the special case).
4. **Play one game with PAX content on** — the PAX toggle in the lobby Settings column
   ("PAX 1.0 fan cards and a PAX relic deck for this game", `SettingsColumn.tsx`). The lobby
   browser listing shows the content set, so confirm it reads as PAX for that game.

## Moments to try on purpose

1. **Card reveal banner collapses to a chip (T-0491).** Get a card revealed ("X REVEALED 1 CARD").
   *You should see:* the banner, then a small chip ("Revealed: …") as soon as a decision window
   opens or after about 6 seconds. Clicking the chip expands it again; X dismisses it. The banner
   or chip never covers a decision window, and the reaction banner never covers its title or
   close button.
2. **Hand dock zone stays clear (T-0492).** Grow your hand to 9+ cards and trigger the hand-limit
   hint. *You should see:* your own strategy-card slot never under the dock or sliced by the
   strategy-card table, the hand-limit hint in its reserved place (not over a decision window's
   Confirm row), the last hand card not running under the strategy slot with a scroll cue when
   more cards hide below/right, and card names whole (no mid-word breaks).
3. **Expired reaction windows end quietly (T-0485).** Let a protective pause or a held
   (Sabotage-style) window run out on its countdown, or let another client close it first, so the
   automatic release probe fires anyway. *You should see:* no error message ("Nobody is waiting",
   "The response window is still open") — the stale/early release is a harmless no-op answered
   `200 {released: false}`. The probe is the client's clock, not presence: a player who stays
   idle through 2 such windows still collects AFK strikes and is auto-passed until their next
   action (R54.12 e).
4. **Strategy windows wait for scenes (T-0490).** Explore a planet ("Done exploring" /
   "Draw Cultural") or reveal a relic (OK button) at a moment when a strategy primary or
   secondary window is due for you. *You should see:* the strategy window does **not** open over
   the exploration scene or the relic reveal; it appears as soon as the scene is closed, with any
   picks you already made kept. While a primary step loads, the window shows the strategy card's
   name and colour header, not an empty "Loading..." box.
5. **Raid Formation after a Scramble reroll (T-0506; if this fails, T-0506 has not landed yet).**
   Play Argent: produce an Anti-Fighter Barrage with more hits than the opponent has fighters,
   and let the opponent answer with Scramble Frequency rerolling the AFB dice. *You should see:*
   Raid Formation damages as many of the opponent's SUSTAIN DAMAGE ships as the **final** dice
   exceed the fighter count (snapshot at roll time), and the choice of ships is offered only
   after the AFB dice are final (R62.11, F_argent 2.1). Settling the count at the first roll is
   the old behaviour — report it against T-0506.
6. **Draw-two faction offers are secret (T-0511; if this fails, T-0511 has not landed yet).** In
   the lobby, turn on "draw two, pick one" and deal. *You should see:* each player sees only
   their own two offered factions; every other seat shows only the faction that seat picked. The
   host sees only the host's own two offers and cannot read or rewrite another seat's offers
   (user decision 2026-12-14; R28).
7. **Watch a running game as a spectator (T-0471/T-0475).** From a second browser/device with no
   seat, use Watch on the running game in the lobby browser. *You should see:* a read-only
   observer view — no hands, secret objectives or held promissory notes, empty hand/offers/
   transactions views — and every action refused. Watching is refused before the game starts and
   after it ends, and at most 16 spectators may watch (R44, "Spectators").
8. **An old save still loads (block 78).** Load a save from before block 78. *You should see:* it
   loads and plays on without errors (the T-0484/T-0486 `GameState` fields are additive).

## Manual-only checks (no sweep reaches these)

1. **N1 — Munitions Reserves offer + reroll** (`docs/audit/2026-12-13/WINDOWS_VERIFY.md:52`).
   To reach it: play the **Barony of Letnev** in a space combat. At the start of a combat round,
   accept Munitions Reserves (spend 2 TG; offer on `COMBAT_ROUND/START`, R62), roll the dice, and
   continue to the assign-hits step with the reroll block open (a second reroll source in the
   same window, e.g. Crown of Thalnos, makes the original case). *You should see:* the Munitions
   Reserves offer and the reroll block shown compactly, and the assign-hits box fully reachable —
   its text not cut mid-line, Auto / Clear / Confirm losses visible (the sweep never reached this
   state; the offer was hidden by the T-0441 filter).
2. **T-0457 — two or more minimized window pills at once**
   (`WINDOWS_VERIFY.md:78`: "no save has 2+ minimized pills; the sweep never minimizes").
   To reach it: minimize two windows at the same time (e.g. a strategy dock and a fleet-pool
   window), with the "Open production" pill also showing. *You should see:* every pill visible
   and clickable, lined up side by side at the default spot — no two pills on top of each other —
   and dragging one pill moves only that pill.
3. **T-0458 — Trade table inside the Trade primary at 1280 px**
   (`WINDOWS_VERIFY.md:79`: no shot shows it; no 1280 px width in the sweep).
   To reach it: set the browser window to 1280×800 and open the **Trade** strategy card's primary
   (the trading table inside its ~632 px window). *You should see:* the table laid out for the
   window it is in — no squeezed or clipped cells — while the 1080 px Transaction window keeps
   its three-column layout.

## Filing a bug report

Click **Bug** in the game header (`bug_reports/README.md`). The browser sends a screenshot of your
view, your short description and the current game state to the host; the backend writes one folder
per report to `bug_reports/` on the host's disk (`<YYYY-MM-DD_HH-MM-SS>_<reporter>`, with
`report.md`, `history.json`, `state.json`, `client.json` and `screenshot.png` when captured).
That folder is git-ignored — never commit it. Alongside the button, note what you expected to see,
your seat/faction and the round/phase; that is what turns the folder back into a finding. Reports
are later promoted to regression cases with `uv run python scripts/bug_case.py
bug_reports/<report_dir> <slug>` (T-0283).
