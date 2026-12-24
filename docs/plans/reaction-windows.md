# Reaction windows, Hold, Undo, dice relics and boosts

Status: AGREED decisions Q1-Q15 (2026-12-23), checked against the rulings. Tickets: T-0885..T-0887 and
T-0890..T-0893. Promises and table talk: `docs/plans/promises-and-deals.md`.

Corrected in `docs/rules/` before the code of the ticket that touches them: `R59.md:20` (The Silver Flame brings in The
Fracture on every result, `C_relics.md:118`), `R59.md:35,46` (Heart), `R53.md:299,301` (PAX Tactical Bombardment does
get Assail's +1, `docs/rules_pax/C_action_cards.md:231`; the code already does), `R53.md:319` (window length), and
the sections that describe today's timing: `R44.md` 44.7, `R54.md` 54.10-54.13 and 54.15.

## Problem

- Reaction windows close before the player can read them and decide; the banner does not say what happened.
- Hold is slow with a big hand and can never return to a window that has just closed.
- Undo is refused for about 4 in 10 moves of a solo game, mostly after the end of the turn or a pass.
- The second "Sustain now" of a combat round opens no window, although Direct Hit is still legal.
- The game never waits for The Crown of Thalnos or Heart of Ixth; Heart works on combat dice only, although its
  text says "After any die is rolled".
- It is unknown whether the Boosts panel offers every effect it should.

Measured on copies of two saves (14 windows): every window ran to its timer, none was closed by a play or by
passes. Hold candidates with a 113-card hand: median 601 ms, max 3773 ms. Undo available: 90/143 and 35/57 states.

## Non-negotiables (user)

- Nothing may reveal that a player has, or does not have, a playable card.
- The table game must not get longer.
- Rulings decide how a rule works; `docs/rules/R<NN>.md` is corrected before code.

## Solution

### 1. Window timing

1. Solo with bots: no timer. The window waits for Play or Pass.
2. Network: each window draws ONE secret random close moment, independent of hands and shared by all players. It
   replaces the per-player auto-pass moments (`reaction_window.schedule_auto_passes`).
   - Outside combat, strategy-card pause included: 4 s to 20 s, skewed early, about 8 s on average.
   - In combat: at most 10 s, about 5 s on average.
3. "More time" adds 10 s, once per player per window. Every eligible player sees the button, with or without a
   card, so it can be a bluff. Picking up a card or opening its form uses it automatically. The table sees only an
   anonymous "someone asked for more time".
4. The clock does not freeze when a card is picked up: a freeze would reveal the card.
5. The bluff schedule keeps its `human_seat_count(state) >= 2` condition.

### 2. Window information

Visible at once, without a click, in every reaction window including Sabotage:

1. What happened: who, what and where (system, planet, unit, number of hits).
2. What you can play: name and full text. Visible to that player only.
3. What happens if you pass.
4. The last 3 important events, without passes and technical entries.
5. After the window closes: a non-blocking notice of about 4 s with the result.

### 2b. Reactions move to the Decisions panel (user, 2026-12-24; not a ticket yet)

After seeing the window over a battle in the running game (T-0877 Round 2: it takes almost half of the screen and squeezes the battle under it).
Replaces the layout of section 2 and the fixed slot at the top (user decision of 2026-12-09, `AGENTS.md` "Window layout").

Decided by the user:

1. Everywhere: map, battle, invasion, agenda and Sabotage. The large window at the top goes away.
2. A reaction is a decision in the existing Decisions panel, which already shows above everything. No scene shrinks or moves because of it.
3. Several playable cards are asked one after another: one card at a time, after Skip the next one.
4. Visible without hovering: the sentence of what happened, and "If you pass". The full card text on hover. The last 3 events are not repeated there, they are in Activity.

**Settled 2026-12-24 in `docs/plans/notices-and-decisions.md`**, which wins over this section and over point 5 of section 2. The list below is history.

Open at that time:

- Order of the cards, and whether there is a way to pass on all of them at once.
- Network: Skip on one card must reveal nothing; the pass reaches the server once, after the last card. What the panel shows a player without a playable card, who can still
  bluff with "More time" (section 1).
- Where "Pass this combat", "Ask me only when it concerns me", "More time" and Hold go; dragging the card from the hand stays.
- The rule that the panel folds to its pill while another decision window is open (`AGENTS.md`) cannot hold for a reaction during a battle.
- Touches: T-0877 step 4 (replaced by this), T-0901 (the sentence of Sabotage), T-0890, T-0891 (their windows).

### 3. Sustain Damage windows

1. Every "Sustain now" opens its own window, also the second one of the same player in the same round.
2. "Confirm losses" opens one shared window, and another after each Direct Hit that was played.
3. "Sustain now" is shown only with at least 2 hits to assign, with a clearer description: use one ship's shield
   and wait for Direct Hit.

### 4. Hold and Undo

1. Hold can return to a window that closed without a play. The existing blocks stay: dice, draws, phase change,
   the 8-step limit, an earlier hold rewind or play.
2. The Hold candidate list must not re-evaluate the whole hand for every snapshot.
3. Undo, solo: reaches back through the end of the turn and bot moves, up to a dice, draw or phase block.
4. Undo, network: own steps only, but an empty closed window no longer blocks it.

### 5. The Crown of Thalnos

The game waits for the owner before hits are assigned, only when the relic is usable and can change the outcome.
Relics are public, so the wait reveals nothing. It rerolls the owner's combat dice only (C_relics, The Crown of
Thalnos) and comes before other abilities (`R_rerolls.md:12`).

In a PAX game the card is different: it rolls its own dice every space combat round and rerolls nothing
(`docs/rules_pax/C_relics.md:239`), so there is nothing to wait for. Its dice still count for Heart.

### 6. Heart of Ixth (separate ticket)

1. One shared step for every roll in the game: roll, then all rerolls (`R_rerolls.md:12`), then a chance for Heart on
   the final dice, then the effect. Once Heart is used, that roll is not rerolled any more.
2. It asks after any player's roll, neutral units included, only when the card is ready and +1 or -1 changes the
   outcome of some die.
3. Time: solo none; network 20 s, in combat 10 s. The table sees who it is waiting for.
4. Two ways to decline: "Not now" and "Don't ask until the end of this combat". The Silver Flame and gravity rift
   rolls always ask.
5. The player clicks a die on the 3D table. Only dice that matter are highlighted. The outcome is shown before
   confirming ("3 to 4: your Cruiser survives"), then +1 or -1.
6. The "0" side is 10 (C_relics, Heart of Ixth). A result stays within 1-10, as in the engine today; no ruling says
   so, but no roll in the table has an outcome that depends on it.
7. Bots use Heart on every kind of roll.
8. Rolls that "combat roll" modifiers do not touch (Anti-Fighter Barrage, Space Cannon, Bombardment, Ambush,
   Courageous to the End, Apollo) are included. A modifier is always worded "apply" (`R_modifiers.md:10`); Heart says
   "add or subtract 1" after "any die". No ruling names Heart here: this is our reading, on the user's approved list.

Rolls to cover:

| Roll | Where |
|---|---|
| Combat and its rerolls (Crown of Thalnos, Fire Team, Munitions Reserves, Agnlan Oln) | `battle.roll_round`, `battle_rerolls.py` |
| Crown of Thalnos own dice (PAX) | `battle._roll_thalnos` |
| Anti-Fighter Barrage | `battle.py:958-1037` |
| Space Cannon | `space_cannon.roll_cannon`, `reroll_entries` |
| Bombardment | `invasion_bombard.py:468`, `combat_bombardment.py` |
| Gravity rift | `movement.roll_rift_exit`, `movement._resolve_rift_losses` |
| Breakthrough roll (1 or 10 brings in The Fracture) | `fracture.roll_for_fracture` |
| The Silver Flame | `hooks/relics_actions.py:560`, `hooks/relics_pax_b.py:1575` |
| Metali Void Armaments (PAX) | `hooks/relics_pax_b.py:1743` |
| Plague, Courageous to the End, Tactical Bombardment | `hooks/action_cards_units.py:369`, `hooks/reactions_combat.py:957`, `hooks/action_cards_economy.py:335` |
| Ixthian Artifact | `hooks/agendas_directives.py:255` |
| Infantry II, Spec Ops II, Letani Warrior II revival | `hooks/technologies_passive.py:194` |
| Ambush, Deorbit Barrage, Dimensional Anchor, Bastion hero | `hooks/factions/mentak.py:199`, `saar.py:1081`, `cabal.py:446`, `bastion.py:761` |

Most rolls outside combat apply their result in the same call, so each needs a seam between roll and effect.

### 7. Boosts

Agreed 2026-12-23 (Q13-Q15). Audit: 41 official and 4 PAX registrations exist; none was found to be wrong.

1. Add the missing ones:
   - Ticked by the user on 2026-11-27 but never registered: Myru Vos (`firmament.py:1083`), Vos Hollow
     (`firmament.py:1446`).
   - Lost in a PAX game, because the PAX card replaces the official one and has no registration of its own:
     Emissary Taivra, I48S, Ggrocuto Rinn. Mathis Mathinus also loses it, correctly: his PAX text helps only the owner.
   - No way to ask today: The Acropolis, JR-XS455-O, Temporal Command Suite, Production Biomes (official and PAX).
     The last two were left unticked on 2026-11-27; this decision replaces that one.
   - PAX passage permissions ("unless you allow it"): Sai Seravus, Aerie Hololattice.
2. Not boosts: action cards (listing one would reveal a hand), Quantum Datahub Node (a swap of strategy cards,
   agreed in chat), Aello and Jae Mir Kan (`R54.md` 54.15 e).
3. The panel has two parts. "Now": can be requested. "Later": greyed out, with when it works or why it does not
   (for example an exhausted agent). Only public information is shown.
4. Every request ends with a result for the requester: accepted, declined, or no answer and nothing paid. In
   network play the owner has 20 s, not shortened by the random close moment of section 1.
5. When a boost becomes available, the decision window that is already open shows a small hint with "Ask". It stops
   nobody and other players do not see it.
6. Boost tests for Dame Briar and Ahk Ravin, which have none, and for every addition above. The stale list in
   `R54.md` 54.15 e is corrected.

## Testing decisions

- Core tests inject `now` and a seed: close-moment range, independence from hands, "More time", solo without timer.
- A regression test per confirmed bug: the second Sustain window, and the wait for Thalnos and Heart.
- One Heart test per row of the table above, plus a guard that finds a die roll bypassing the shared step.
- API scenarios for new endpoints (`test_flow_coverage.py`, `test_actor_guard.py`); viewer-private data stays private.
- Frontend tests query by ARIA role. Layout belongs to the whole-screen design ticket (`owner: designer`).

## Out of scope

- Sources that are not enabled in the game.
- New dice animations.
- Freezing the clock in network play.
