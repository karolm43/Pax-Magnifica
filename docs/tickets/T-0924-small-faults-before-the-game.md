---
id: T-0924
title: Small faults on the way to a game - pictures that wait, a screen that jumps, a fleet without numbers
status: open
owner: builder
scope: frontend
created: 2026-12-25
---

## Goal

After `start.cmd` the portraits of the lobby come first and the rest of the game loads behind them. The start screen no longer slides up. The setup of the home system says how many ships wait in space.
The colour picker of a seat shows the suggested colours of the faction, and nothing in it overlaps.

## Context

Points 1 to 4 were seen in T-0882 and are older than it; point 5 is what its last review left over; point 6 was reported by the user on 2026-12-25. Line numbers of 2026-12-25, on the code with T-0882.

1. **Pictures wait.** Opening the room also loads the whole game screen ahead (`frontend/src/pages/StartScreen.tsx:415`). With Vite, which `start.cmd` uses, these are about 850 modules to compile on the first start; portrait and
   emblem of a chosen faction came after 23 s and 60 s on a fully loaded computer, and in less than 1 s once the server was warm.
2. **The screen jumps.** `frontend/src/pages/StartScreen.module.css` `.root` has `overflow: hidden`, and the enlarged main menu behind it makes it scrollable: a change of focus can push the whole screen up by some pixels (seen in the Milty draft).
3. **Ships without numbers.** `frontend/src/domains/setup/HomeSetupPanel.tsx:348-364` lists the ships "In space" by type only: the Hacan start with 2 carriers and 2 fighters.
4. **Custom clock.** `frontend/src/domains/setup/creator/LobbyCreator.tsx:427-433`: an emptied field jumps to 0, so a number of two digits cannot be typed anew.
5. **The room, when a seat changes hands** (`frontend/src/domains/setup/room/`): `LobbyRoom.tsx:497` keys `SeatRow` by track only, the editor (:519) by track and owner, so an open colour popover passes to the next person;
   `SeatEditor.tsx:90-99` writes the name by index after an awaited swap and can name somebody else's seat; `AccountScene.tsx:88-91` (`domains/account/`) clears a missing nick error when the password is edited;
   Escape inside the native select of the editor also leaves the editor.
6. **The colour picker** (`frontend/src/domains/setup/room/ColourPopover.{tsx,module.css}`, opened from the colour strip in `SeatRow.tsx`). The user: things overlap and there is no "suggested". Reproduced with Hacan on seat 1; one cause for both:
   - `.unitRow` has no `--unit-fit`, so the ships are drawn in their natural size (dreadnought 65 px) and wrap to two lines;
   - `.popover` is a flex column with a `max-height`, and the fixed `min-height: 34px` of `.unitRow` lets it shrink: 29 px high with 126 px of content. The ships cover the heading "Preferred by The Emirates of Hacan" and its first colours.
   - The suggestions themselves work: `preferredColorsOf`, and every playable official faction has `preferredColours`. A seat on "Random faction" has no such block and nothing says why.

## Steps

1. Start the preload of the game screen when the pictures of the room in view have loaded, or after a short time at the latest. The game must not open later than today: measure from "Start game" to the board, before and after.
2. `overflow: clip`; check that nothing that has to scroll on the start screen stops scrolling.
3. The number at each ship; find out first which data say it (the starting fleet of the faction in the same view), nothing hardcoded. If the backend does not send it, say so in `## Result` and leave the point.
4. The field may be empty while typing; the value is taken on blur or Enter, an empty one falls back to the last value.
5. The same key for `SeatRow` as for the editor; after the swap the name goes only to a seat that still has the same owner; an edit clears only the error of its own field; Escape that closes a select stays in the editor.
6. The unit preview is one row that fits the popover (`--unit-fit` on the container, `AGENTS.md`), and no block of the popover shrinks below its content. The heading reads "Suggested for <faction>", first under the preview;
   without a faction one line says that suggested colours come with a faction. Same wording in the tooltip of a swatch. Taken colours keep their seat number and the swap.
7. A vitest case for each point where one is possible.

## Done when

- On a freshly started dev server a chosen faction shows its portrait before the game screen starts to load.
- A change of focus does not move the start screen.
- Hacan: "2 Carrier, 1 Cruiser, 2 Fighter", or the reason in `## Result`.
- Hacan on a seat, colour picker open, at 2560x1440 and 1366x768: the preview, "Suggested for The Emirates of Hacan" and its colours are readable without scrolling and nothing overlaps; the same for a seat without a faction. One final shot.
- `## Result` has the two times of step 1 and `### Anti-vacuity`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/setup src/domains/account
npx vitest --run src/pages src/domains/setup src/domains/account
npm run build
npx playwright test e2e/solo-game.e2e.ts e2e/opening.e2e.ts
```

## Out of scope

- The look of the screens (T-0882) apart from point 6, the main menu, the opening story.
