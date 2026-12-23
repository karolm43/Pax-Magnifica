---
id: T-0885
title: Reaction windows - no timer in solo, one secret close moment in network, a window for every Sustain
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

Alone against bots a reaction window waits until the player plays or passes. With other people it closes by itself at a random
moment that nobody can read anything from, and the table game does not get longer. Every "Sustain now" gives the others their
chance for Direct Hit, also the second one in the same round.

## Context

- Spec: `docs/plans/reaction-windows.md` sections 1 and 3. User decisions 2026-12-23, checked against the rulings. Line numbers are from that day.
- **Non-negotiable:** nothing may show that a player has, or does not have, a card. The game must not get longer.
- Timing today: `src/core/reaction_window.py` (`expired:108`, `auto_passers:233`, `bluffing:267`, `bluff_offset:284`, `schedule_auto_passes:299`,
  `quick_settle:318`, `record_timeout:403`, `ask_for_time:435`), used by `reaction_pause.sync:556` and `card_hold.begin:129` (Sabotage). There is no
  background loop: `StateService.settle_due` (`src/api/state_service.py:266`) closes windows on any request, clients probe `release`.
- **Solo** (`bot_seat.human_seat_count(state) < 2`): a window in which the human can do nothing closes at once, as today. A window that stays has
  no time limit and shows no clock.
- **Network**: one close moment per window, drawn from the secret seed and the window key like `bluff_offset`, never from hands, players or
  passes. Suggested draw: 4 + 16 * u^3 s outside combat (average 8), 3 + 7 * u^2.5 s in combat (average 5). Strategy-card pause and Sabotage hold included.
  - It closes sooner only when every eligible human has clicked Pass. A pass made by the engine (no card, declared pass, muted card) never
    shortens it, because that would tell the table something.
  - The moment is private (`src/core/visibility.py`). The client knows only the longest possible time and must not show a countdown to the real end.
  - "More time": +10 s, once per player per window, also for a player the engine has passed for. Others see only that somebody asked.
  - Picking up a card or opening its form asks for more time by itself. The freeze of the Sabotage clock is removed
    (`card_hold.freeze:343`, `unfreeze:364`, routes in `src/api/routers/action_cards.py:203,219`, `HeldPlayBanner.tsx:71-75`): it would show the card.
  - Windows wait for nobody any more, so they give no AFK strike and AFK does not pass windows for a player (`R54.md` 54.12 e changes).
- **Settings**: window length, strategy pause, bluff range and Quick windows lose their effect. Their controls leave the UI
  (`SettingsModal.tsx`, `CurrentGameReactionWindow.tsx`, `TurnControls/ReactionSettings.tsx`, `GameScreen/Wheel.tsx`); old saves and lobby drafts with these
  fields still load. Pass declarations and muted cards stay.
- `cooperative.expire` (`src/core/cooperative.py:1095`) uses `window_seconds`: it gets its own constant of 20 s in network and no limit in solo (T-0890 builds on it).
- **Sustain** (`docs/rules_tirules/C_action_cards.md:124,126`, `R_sustain_damage.md:25-26`: a Direct Hit for each sustain, and the owner decides about the
  next ship only after the answer):
  - `battle.sustain_one` (`src/core/battle.py:2673`) never calls `_hold_for_sustain:2770`, and the window key is already in `reaction_pause_seen`
    (`reaction_pause.sync:574`). So the second "Sustain now" of a round opens nothing although Direct Hit is legal. Proven on the live engine.
  - `assign_combat_hits:2335` opens one shared window for the ships sustained in it; after each Direct Hit played another one opens, as long as another
    sustained ship can still be hit. Look at ground combat too (`:2784` asks for ships only) and keep what the rulings allow there.
  - "Sustain now" (`frontend/src/domains/battle/BattleCenter.tsx:617-635`, `battleAssign.ts:308`) is shown only with at least 2 hits left to assign.
    New text: "Use one shield and wait", tip: "This ship sustains now. The others may answer with Direct Hit before you assign the remaining hits."
- Autonomous bots answer windows themselves (`R65.md` 65.9) and play at the same moments as before.

## Steps

1. `docs/rules/R54.md` 54.10-54.13 and 54.12 e, `docs/rules/R53.md:319` (window length of Sabotage and queued plays): the new timing with "user decision
   2026-12-23" as source. Rules text first, then code.
2. `src/core/reaction_window.py`, `reaction_pause.py`, `card_hold.py`, `game_state.py`, `visibility.py`: the timing above. `schedule_auto_passes`, the
   per-player moments and the freeze are deleted, not left beside the new way.
3. `src/api/state_service.py`, `src/api/routers/{reaction_pause,action_cards,reaction_settings}.py`, `src/api/web_game.py`, `src/api/schemas/setup.py`.
4. `src/core/battle.py`, `src/core/reaction_pause.py`: a window for every sustain, with its own key.
5. Frontend: `BottomHandDock/{ReactionPauseBanner,HeldPlayBanner,reactionWindowParts,useWindowCountdown}`, the settings controls, `entities/data/types.ts`, the
   Sustain button. Plain layout with the existing parts; the look belongs to T-0877.
6. Tests in the files of `## QA`; the ones that pin the old lengths change with the rule and are named in `## Result`.

## Done when

- Solo: with a playable card the window is open after 10 minutes of the injected clock; without one it does not stop the game.
- Network: over 2000 window keys the close moments lie within 4-20 s with an average of 7-9 s (combat: at most 10 s, average 4.5-5.5 s); two states that
  differ only in hands give the same moment, and the same answer to every `release` probe.
- One player passes by hand and the engine passes for the other: the window does not close early. Both click Pass: it closes.
- "More time" works once per player and window, also without a card; picking up a card uses it; the view of the others carries no name.
- The payload for any player or spectator contains neither the close moment nor who was passed by the engine.
- Two "Sustain now" in one round open two windows and Direct Hit can be played in each; a sustain with 1 hit left shows no such button.
- Undo or a replay of the same step gives the same window.

## QA

```bash
uv run pytest -q tests/test_reaction_pacing.py tests/test_reaction_bluff.py tests/test_reaction_window.py tests/test_reaction_pause.py tests/test_card_hold.py tests/test_battle.py tests/test_reactions_combat.py tests/test_web_data.py tests/test_cooperative.py tests/test_visibility.py tests/test_actor_guard.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell src/domains/battle src/domains/settings src/domains/setup src/api
```

## Out of scope

- What the window says about the event (T-0886), Hold and Undo (T-0887), The Crown of Thalnos and Heart of Ixth (T-0891, T-0892).
- New looks. A backend restart is needed: say so in `## Result`.
