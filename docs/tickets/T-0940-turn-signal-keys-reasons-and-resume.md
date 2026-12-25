---
id: T-0940
title: The game calls you when it is your turn, says why something cannot be used, and has keys for pass and hand
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

With the game in a background tab the title of the tab and a sound say that it is the player's turn or that the game waits for them. A technology or a leader that cannot be used says why, as a card in the hand does. Pass and hand have a key, and no key ends a turn by
accident. The main menu can always resume the last game that can be opened.

## Context

User decisions 2026-12-25: sound and tab title only while the game is in the background, with a switch in the settings, no system notifications; keys for the end of the turn and pass open the ordinary confirmation. How the turn looks **on** the screen is T-0941.

1. **Whose move.** `waitStatus()` in `frontend/src/domains/network/waitReasons.ts:25` says `mine` from the public `waitReasons`. In a reaction window that list names **every** player who could react, whatever they hold. Use only this source: never playability, hand,
   passes or offers, or the signal tells who holds a card.
2. **Title.** `useDocumentTitle`, used in `GameMapPage.tsx:168`: "X to move", the same for everybody. **Sound.** Role `turn` (`voiceCues.ts:188`) and `notify` (`AbilityPrompts.tsx:236`) exist; `audioSettings.ts:10` has volumes and mute, no switch for one kind.
3. **Reasons.** Cards, notes and relics have `{playable, reason}` and show it on hover and click (`HandCard.tsx:317`, `:405`). Technologies show only "Locked" or "Missing N" (`TechnologyOverlay.tsx:113`); leaders only a state (`LeaderWing.tsx:20`).
   While the answer about a card is still loading, the card looks playable (`HandCard.tsx:292`).
4. **Keys.** `frontend/src/hooks/useKeyboardShortcuts.ts` and the list in `KeyboardShortcutsModal.tsx:19`. `Shift+E` ends the turn **without a question** today; pass has a dialog (`TurnControls.tsx:282`) but no key; the hand has none. Keys are silent in text
   fields, open windows and while a decision is open.
5. **Resume.** "Continue" in `MainMenu.tsx:190-235` exists when the current save is valid. When it is empty, broken or a test game from the lab, there is no button, although an older valid save lies in the list.

## Steps

1. One hook for "the game waits for me" on `waitStatus`, for title, sound and later T-0941. Title: "Your turn" or "Waiting for you" first, then the name of the game; back to normal when the answer is given.
2. Sound in the background: once per change, not again for each new decision of the same turn, nothing while the page is visible beyond today's sounds, nothing in a solo game while bots move. A switch in the sound settings, on by default.
3. Reasons: the engine's own words for a technology and for a leader, from the checks that already refuse the action (`src/core/technology.py`, `src/core/hooks/`), sent with the data the windows read. No second set of rules in the frontend. The tooltip of
   `HandCard` is the pattern. A card whose answer is still loading cannot be picked up.
4. Keys: `Shift+E` opens a short confirmation, Enter confirms, Escape goes back; the button on the screen works as today. `Shift+P` opens the existing pass dialog. `i` opens and closes the hand. All three in the help window, all three silent where the others are.
5. "Continue" resumes the current game; when that one cannot be continued, "Resume last game" loads the newest valid save. The line under it names round and players. Guests see no change.
6. Tests for every point, among them: two players in one reaction window, one with and one without a fitting card, get the same signal.

## Done when

- Two browsers, one in the background: title and one sound when the turn comes, and when a vote or hits are due; the switch turns the sound off.
- No signal differs by the content of a hand.
- Every greyed technology and leader has a reason in words.
- `Shift+E` pressed twice by accident does not end the turn.
- A server started with an empty new save shows "Resume last game" and opens the right one.
- `## Result` has the list of risk cases and `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_technology.py tests/test_leaders.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/pages src/shared/audio src/domains
npx vitest --run src/hooks src/pages src/shared/audio src/domains/network src/domains/technology src/domains/player src/domains/game-shell
npx playwright test e2e/solo-game.e2e.ts
```

## Out of scope

- The visible signal on the screen (T-0941), system notifications, own key settings, legality rules.
