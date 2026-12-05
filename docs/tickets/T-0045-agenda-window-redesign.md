---
id: T-0045
title: The Galactic Council looks like a council and leads you through the vote
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

The agenda phase is a highlight of the round: the agenda card is the centre of the room, everyone sees at a glance who has voted for
what and who is next, the player knows exactly what to do, and the result lands with weight. Nothing about
the rules or the order of the steps changes.

## Context

- **Needs T-0049** (split, pure functions and tests, built by DeepSeek): step 6 and most of step 8 are done there. This ticket is layout, style and motion.

- User, 2026-12-04: "I do not know whether you have looked at the UI of the agenda phase, whether it is nice; check it."
- `domains/agenda/AgendaOverlay.tsx` (1400 lines, three equal panels `Senate | Podium | Ballot` on `agenda2.jpg`), `AgendaOverlay.module.css`,
  `AgendaMapPick`, `AgendaPassButtons`, `GameStateAgenda`. Steps: REVEAL, VOTE, TIEBREAK, COUNTED, RESOLVED, COMPLETE; rules in `docs/rules/R51.md`.
- What the orchestrator sees in the code: three text columns of the same weight; the agenda card is a plain box and not the hero of the
  screen; long explanations at 12.5 px in every step; planets to exhaust squeezed into the narrowest column; the same votes shown three times
  (hemicycle, roster, outcome bars); the tones of a web dashboard (rounded pills, Tailwind colours) next to the TI plates used elsewhere; no
  moment for the reveal, the count or the result.
- Must stay: planets as outcomes are chosen only on the map; "All ready" is allowed (spending); every special case that exists today (Covert Legislation,
  Executive Order, Representative Government, Genetic Recombination, Predictive Intelligence, Xander, riders and their order, Miscount
  Disclosed, unresolvable agenda, manual outcome, trade from the council, hide / return pill). The hand dock keeps its place at the bottom.
- Reuse: `ds/`, `styles/tiChrome.css`, `PlanetCard`, `CircularFactionIcon`, `FactionPortraitLayer`, `Named`, the card look used in the hand and in `LawCard`, the
  look of the battle window and the strategy card table. No new image or sound files; existing sounds through the existing helpers.

### Handoff of the first session (2026-12-04, no source change)

- 58 pictures "before" in `frontend/test-results/agenda/before/` (`<3p|6p|8p>-<case>-<1366|1920>.png`). Not usable, take them again:
  `6p-resolved-waiting-1920` shows the loading screen, and by their size (5-8 KB) `6p-covert-voter-1366`, `6p-executive-1366`, `6p-rider-order-1366`,
  `6p-resolved-speaker-1366`, `6p-unresolvable-1366` and `6p-counted-waiting-1920` are empty; check `6p-counted-waiting-1366` (272 KB) too.
  Wait for the dialog "Galactic Council - agenda phase" before every picture.
- Seen by the orchestrator (`6p-vote-voter`): three dark columns, the middle and the right one half empty; the card is a box like any other; the
  background picture is not visible; votes of one player are shown in the half circle and in the list; at 1366 x 768 the sixth row, the speaker, is cut off.
- **Decision: the half circle stays.** It is the one part with character. It becomes the chamber itself: the agenda card stands in its middle, the
  seats around it carry the player (icon, colour, order, speaker, voting now, vote cast). The list of players below it and the legend go.
- Help button: `tutorial/HelpPopover.tsx:17` accepts an inline `{topic, title, lines, chapter: "agenda"}`, `microHelps.ts` needs no edit.
- Status line to imitate: `battle/BattleStatusLine.tsx:28`, CSS `BattleOverlay.module.css:1462`; `waitStatus` in `network/waitReasons.ts`.
- `styles/overlays.css:68` already reserves 66 px for the hand dock through `data-fullscreen-overlay`.
- Guards: `styles/reducedMotion.test.ts`, `minFontSize.test.ts` (11 px). Motion `shared/motion/motionPolicy.ts`, sound `playUi` in
  `shared/audio/uiSounds.ts:40`, law look `objectives/components/LawsInPlay/LawCard.tsx`. `PlanetCard` is 44 x 150 px.
- Controls to keep, lines in `AgendaOverlay.tsx`: covert 613, revote 634 and 1234, map pick 648, manual 736 and 1136, riders 754 and 1200,
  unresolvable 927, Genetic Recombination 881 and 993, Representative Government 968, Executive Order 1056, Xander 1066, Predictive
  Intelligence 1072, trade 1384, pass buttons 1424, return pill 1466.
- Tests today: only `AgendaMapPick.test.ts` and `AgendaPassButtons.test.tsx`; the window has none.
- Test setup: the engine seats 1 to 6 players here, the 8-seat pictures add two seats to the page's data. Special cases: patch
  `gameState.agendaPhase` with `page.route("**/web-data*")`, the viewer with a faked `**/network/me`. Base table: `POST /game/new`, then `PUT /state`
  with `setup: null`, `phase: "AGENDA"`, `custodians_removed: true`.
- Keep for T-0046: the dialog name and the labels "Ballot", "Outcomes", "Voting order", "Riders".
- Scripts: piped inline into `node --input-type=module -` in `frontend/`; `rg` is not installed.

## Steps

1. Look first: the window in every step with 3, 6 and 8 players, as voter, as waiting player and as speaker, at 1366 x 768 and 1920 x 1080; elect agendas with a
   planet, a player, a law and a strategy card; long texts. Pictures before any change go to `frontend/test-results/agenda/before/`.
2. Layout: the agenda card large in the middle as a real card; For / Against (or the list of outcomes) as two sides or a compact list directly under it, with the votes
   growing there; the seats around the chamber as the one place that shows who votes when and how, in voting order with the current voter lit; the ballot at the bottom
   or side, wide enough for the planet cards and only there when the viewer votes. Everything else (deck, laws, history, riders) is secondary.
3. One sentence says what happens now and whom the table waits for, always in the same place, in the manner of the status line of the battle window. Explanations of rules go behind the
   existing help button.
4. Voting: chosen outcome, exhausted planets and number of votes read as one sentence on the button ("Cast 7 votes: For"). Disabled buttons say why.
5. Motion, short and skippable by simply acting: the card is turned over at the reveal; a vote travels from the seat to its outcome and the number
   counts up; at the count the winning side lights; the result is stamped on the card (passed, rejected, elected, vetoed, discarded) and a law slides to the laws in play.
   Reduced motion: the end state at once. No timer ever delays the game or a button.
6. Split the file: one component per part, the rules-facing logic (seats, possible votes, colours, texts) as pure functions with tests. Comments that are touched become English.
7. `tutorialTarget`s are not added here; give the parts stable roles and accessible names so that T-0046 can use them.
8. Tests: one per step and per role (voter, waiting, speaker), each special case keeps its control, names and roles as listed in the existing tests.

## Done when

- Pictures of every case of step 1 after the change next to the ones before.
- No scrolling at 1366 x 768 for an agenda with two outcomes and six planets; nothing hidden behind the hand dock.
- A whole agenda phase played in the browser as speaker and as a normal player without an error in the console.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda src/domains/game-shell src/styles
npm run build
```

## Out of scope

- Rules, the API, the epilogue, the status phase, the tutorial (T-0044, T-0046), `docs/`.

## State on 2026-12-04, 14:30 (designer stopped for the usage limit)

- Built, in `frontend/src/domains/agenda/`: card in the middle of the hall, seats on the arc (order, speaker, voting now, vote), outcomes beside the card, one status line with help,
  record on the left, ballot on the right. New `CouncilStatus.tsx`, `councilMotion.tsx` with a test. Motion: card turn, vote flight with count-up, winner lit, stamp, law to "Laws in play".
- Special cases. Card: Covert, Miscount, unresolvable warning, map pick, manual text field. Ballot: Executive Order, Xander, Predictive Intelligence, Genetic, Representative, rider order,
  discard, No whens / No afters. Riders on the outcomes and in the record; trade and Show board in the title bar.
- Names for T-0046: regions "Senate", "Agenda", "Ballot"; lists "Voting order" (`aria-current="step"`) and "Outcomes"; `status`; group "Planets to exhaust for votes"; "Council record";
  "Riders"; button "Help: Voting in the Galactic Council".
- QA reported by the designer: eslint clean, vitest `agenda` + `styles` 56 passed, no `tsc` errors in agenda.
- Left: (1) all "after" pictures again and the overlap check, because the main button moved to the bottom right after them; (2) a whole agenda phase played to the end in the browser, with the
  console errors listed; (3) vitest `game-shell`, `npm run build`.
- Open finding: the first voter's Cast had no effect for several tries after a reveal (suspect: the reaction window, unproven). The hand dock opens itself when the viewer may react
  (`BottomHandDock.tsx:537`) and covered the main button, hence the move. At 1366 px 12 planets beside a record scroll sideways.

### Check by a builder, 15:00

- A whole agenda phase (two agendas, 6 clients) played to the end; no console errors of the agenda window. `tsc`, eslint clean, vitest agenda + game-shell + styles 392 passed, `npm run build` OK.
- Cast finding solved: `POST /agenda/vote` answered 422 while the reaction pause was open and the window swallowed it. Cast and Abstain are now disabled with the reason (`agendaView.ts`, `VoteStep.tsx`).
- The look is accepted by the orchestrator (`6p-vote-voter-1366.png`).
- In work: card and outcome icons missing in `_react-p1-1366.png`, status line during the pause, "10 of 12 votes" with everything selected, clipped record, five missing pictures.
- Known, not fixed: the reaction banner covers the deck numbers in the title row for up to 20 s; at 1366 px 12 planets scroll sideways and a long outcome list scrolls.

### Review, 15:25

- Solved: the missing card was the first 0.6 s of the card turn; "10 of 12" came from an inconsistent test fixture; status line during the pause; record scrolls to its end; five pictures taken.
- `reviewer`: no button, API call, special case or permission check of the old window is lost. Nine smaller findings (silent refusals of the engine, controller of a planet only as an icon,
  rider order during a pause, help texts, headings, tests) are with the builder `ses_dbec7732dffe00dlwoWZ2YeQml`. When they are green, T-0045 and T-0049 can be closed.
- For a designer later, small: the reaction banner covers the top edge of the agenda card (its type, for example "Directive") and the deck numbers in the title row.

## Result

- The window is redesigned as described in "State on 2026-12-04"; the nine review findings are fixed (refusals stay readable in the window, rider order and votes disabled only in the steps the
  engine blocks, controller of a planet in words, help texts, heading, screen reader text of the vote bar, tests).
- QA, run again by the orchestrator: vitest agenda + game-shell + styles 402 passed, `tsc` and eslint clean. `npm run build` was OK before the last fixes; it runs again at the end of the block.
- A whole agenda phase was played in the browser before the review fixes. Pictures in `frontend/test-results/agenda/after/`.
- Left for a small designer ticket: at 1366 px the reaction banner and the "Action not allowed" notice cover the top edge of the agenda card; a refusal is shown twice (notice and line).
- Names for T-0046 are listed in "State on 2026-12-04".
