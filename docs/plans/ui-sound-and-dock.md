# UI sound redesign + hand dock / turn panel layout pass

**S1-S4 (sound) superseded 2026-12-23** by `docs/UI_DECISIONS.md` (k) and T-0894.

User request 2026-12-21. Decisions taken with the user in the director session the same day.

## Problem

1. The interface sounds (Kenney "Interface Sounds" files in `assets/extra/sfx/ui/`) are disliked. The user wants
   the feel of tionline.app: every hover and every click on a component has a sound, but a weak, quiet one.
   There is also no way to hear and compare the game's sounds outside a game.
2. Opening the Events (Activity) rail moves the hand dock sideways (`--activity-w` feeds the dock's
   `--dock-right-clear`). The dock must stay centred.
3. The hand dock's `Filter` button (which tabs the dock shows) is not wanted.
4. Hand cards are drawn as a boxed tile (border + background + padding). The user wants the bare card with its
   name and a small timing note on it.
5. With Activity open the right side gets crowded: the strategy card zone and the turn action panel sit in the
   right column next to the Activity rail.

## Reference: how tionline.app does it (read from its public bundle, 2026-12-21)

- Own synthesized UI samples (their licence, not reusable). Levels: hover about -34 LUFS, click -27,
  cancel -26, confirm -24; game events -17..-23. Every sound has a label, a category, a priority and a minimum
  gap between repeats; a burst limiter drops low-priority sounds.
- One capture `click` listener picks the sound: buttons whose label starts with cancel / close / back / no /
  dismiss get "cancel"; plain / ghost / tab / icon buttons get "click"; primary buttons get "confirm".
- One capture `pointerover` listener, mouse only, plays "hover" once when the pointer enters a new button.

We copy the model, not the files.

## Solution (decisions)

| # | Decision |
|---|---|
| S1 | All UI sounds are **synthesized in WebAudio from code recipes** (no sample files). The Kenney UI files stay on disk but are no longer played. |
| S2 | **Hover sound on every clickable element** (same selector as the click listener), mouse only, once per element entry, very quiet (about 7 dB under click), opt-out `data-sound="none"`. Map hexes and planets are not included. |
| S3 | Click picks click / confirm / close (cancel-like label) / select / tick as today plus the label rule. |
| S4 | New dev page **`/dev/sounds`**: every sound in the game (UI synth, battle/map SFX, faction voices, music) with Play, a "when it plays" label, and for UI synth recipes live sliders plus a "copy recipe" button that produces the TypeScript literal to paste into the recipe file. |
| D1 | The hand dock is **always centred on the viewport** and keeps its width when Activity opens; the Activity rail may cover its right edge on narrow screens. |
| D2 | The `Filter` button and the `ti4_hand_tabs` setting are removed; all tabs always show. |
| D3 | A hand card is the **bare card image** (no tile box) with a bottom strip: the name on a dark gradient and above it a small pill (action-card timing ACTION / AFTER / WHEN / BEFORE / START / END, objective VP, note faction, relic tag). Playable cards glow on the card edge. |
| D4 | The strategy card zone and the turn action panel move **permanently to the left column**. The designer decides how clock, game state, chat and the two turn panels share the left side (chat may move), with no overlap from 1366x768 to 2560x1440. |

## Tickets

| Ticket | Owner | Goal | Depends on |
|---|---|---|---|
| T-0845 | builder | Synth UI sound engine + recipes, hover listener, cancel-label rule | - |
| T-0846 | builder | `/dev/sounds` page: every sound, play, live recipe sliders, copy | T-0845 |
| T-0847 | builder | Dock centred, Filter removed, timing-label helper | - |
| T-0848 | designer | Bare hand card with name strip + timing pill | T-0847 |
| T-0849 | designer | Strategy card + turn panel in the left column | T-0847 |

## Testing decisions

- Sound: pure functions are tested (recipe catalog complete for every `UiSound`, `soundForClick` label rule,
  hover de-duplication and mouse-only filter via dispatched `pointerover` events, recipe -> node graph in a
  fake `AudioContext`). No audio is asserted by ear in tests; the user tunes by ear on `/dev/sounds`.
- Layout: vitest CSS pins move with the change (`cardZoneLayering.test.ts`, `TableRoll.layout.test.ts`,
  `windowSlots.test.ts`); the geometric slot sweep `frontend/e2e/window-slots.e2e.ts` (T-0741) is the guard for
  D1 / D4 and is re-run after T-0849 (gate row E reads its summary).

## Out of scope

- Battle / map SFX, voices and music content (only listed on the dev page, not redesigned).
- A separate "hover sounds" on/off toggle (the Interface volume slider covers it).
- Map hover sounds.
