---
id: T-0909
title: The notice, the Decisions panel and Activity in one calm, readable look
status: review
owner: designer
scope: frontend
created: 2026-12-24
---

## Goal

You see at a glance what just happened and what the game asks you. The notice, the Decisions panel and Activity look like parts of one game screen and nothing in them shouts.

## Context

- Spec: `docs/plans/notices-and-decisions.md`. T-0908 made it work with plain styles; this ticket owns the whole look of the three together.
- After T-0926 the short Activity (`frontend/src/domains/game-shell/components/GameScreen/Log.tsx`) shows, under each headline, what was found or used; its look is part of this ticket.
- Problems the user named: too many different pop-ups, the battle pushed down by a reaction, Activity hard to read.
- Constraints: `docs/UI_DECISIONS.md` (c), (e), (f), (g), (i), (j), `frontend/src/ds/STYLE.md`, 12 px floor, layers only from `frontend/src/styles/zIndexVariables.css`, gold only for the next
  step, no icons or arrows in place of words, desktop only.
- Hard rules of the spec: the notice reserves no space and never looks like something to answer; the relic keeps its own scene; an open timed reaction is never covered; what happened, the
  card, the other cards and "If you pass" are readable without hovering; the full card text is on hover.
- Places to check: map, battle (panel docked in the centre column), invasion, agenda, technology, strategy pick, the relic scene above an open reaction.
- States to check: one card, several cards, a waiting card, Keep or Take back, nothing to play, Sabotage with a trade offer waiting, a refused action, five quick notices, long names.
- Files: `frontend/src/domains/game-shell/components/{Notifications,ActivityPanel}/**`, `frontend/src/domains/offers/{AbilityPrompts.module.css,DecisionColumn.tsx,ReactionDecision*}`,
  `frontend/src/shared/ui/DecisionFrame/**`, `frontend/e2e/**` selectors.

## Steps

1. Look at the places and states above once in the running game, without saved shots.
2. The look of the notice, the Decisions panel and the Activity lines with their descriptions, as one piece. Behaviour and requests stay as T-0908 left them.
3. The user judges the running game; corrections go under `### Round 2` before tests and reviews.
4. Tests and e2e selectors that the new markup changes; one final set of shots (`docs/tickets/README.md`, `### Screenshots`).
5. `frontend/src/ds/STYLE.md` and `docs/UI_DECISIONS.md`: what was decided.

## Done when

- The user accepts it in the running game.
- Nothing jumps when a reaction opens, a card is skipped, a notice comes or goes, or time runs.
- The notice covers no button the player needs, in any of the places above.
- In a battle at 1920x1080 the open card, Pass and Play are visible without scrolling.
- Another player's move can be read in Activity in one look: who, what, result.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/domains/offers src/shared/ui/DecisionFrame
npx vitest --run src/domains/game-shell src/domains/offers src/shared/ui/DecisionFrame src/styles
npm run build
npm run e2e -- window-slots.e2e.ts
```

## Out of scope

- Which events give a notice, order of decisions, texts of the rules.
- The scenes of the relic, hero, breakthrough, Fracture and Custodians; battle graphics and flight (T-0904).

## Progress

- 2026-12-25: Attempt 2 (fixes after both reviews) done, see `### Attempt 2`.
- 2026-12-25: steps 1 to 4 done, the user accepted the look. Step 5: `STYLE.md` done; `docs/UI_DECISIONS.md` waits for the orchestrator (text under "For the orchestrator").

## Result

**Where to look:** http://127.0.0.1:5285/game. If it is down, in the worktree: `node scripts/ui_refactor_dev.mjs notices --reset --port=5285` (`--reset` = back to the first scene).
The save `saves/t0867/notices.seed.db` is new (round 2, the user is Saar); it is not in git.

| Click | What it shows |
|---|---|
| nothing | Sabotage window: Ral Nel played Uprising on Bereg; under it Ral Nel's trade offer waits as one row |
| the trade row | it opens; the reaction stays open over it |
| Pass, then wait about 40 s | the bots' turns: a notice for each activation and the explored card, Activity fills. The trade offer ends with Ral Nel's turn |
| Activate system, a free spot of system 304 (upper right, red and green ships), Activate system | your tactical action; the agent Captain Mendosa asks |
| Don't use, then Next step | the battle with three cards: Morale Boost, Skilled Retreat, Fighter Prototype |
| Skip, or the name of another card | only the card changes |
| Play Morale Boost, Play card | a notice, and the window opens again with the reason first |
| Stand and fight, and at once a second click | a refused action ("Players may react now") |

**Shots** (`frontend/test-results/T-0909/`): 1 Sabotage and the waiting offer, 2 a bot's turn with a notice, 3 battle, 4 window open again with a notice, all 2560x1440; 7 battle at 1920x1080.
2, 3, 4 and 7 were taken again with the final look (solid notice, plain "Fire barrage").

### Decided

1. *Notice*: a line of Activity that comes by. Quiet ground, thin edge, small picture of the card, coloured name; only a refused action has a red edge. It fades in without a slide longer than 6 px.
   In the strategy pick it stands under the heading, because it covered "See the map".
2. *Decisions*: one plate instead of separate boxes. Open decision and rows lie flat, divided by hairlines; a row is one line (name, what it is). No pulsing, no yellow frame, no coloured labels.
3. *Reaction*, from top to bottom: what happened, the cards as buttons in a fixed order, the open card, "If you pass", Pass / Skip / Play, "Don't ask me...". A Skip moves only the mark. A card has room for four lines, a longer text is on hover.
   A window that opens again says why first; the moment it belongs to is smaller under it.
4. *Gold*: only on a decision the game waits for. "Open the table" and the cards under "You can also use" have a plain button. In a battle "Fire barrage", "Roll", "Confirm losses" and the only retreat are plain while an answer is awaited.
5. *Activity*: emblem in the margin (who), sentence with the name in colour (what), result on its own smaller line. Declined secondaries, "Everyone passed" and "finished the tactical action" are small and grey; a line divides the turns.
   For an `update` entry the emblem is the player the sentence is about, not the player whose move it was (it was wrong in the first version).

### Checked

- Clicked through: map, tactical action, battle. The three buttons stay at the same height for all three cards; five quick messages move neither the panel nor Activity nor the hand. At 1920x1080 Pass and Play are visible without scrolling.
- With changed page data only: waiting card, Keep or Take back, nothing to play, refused action.
- A long notice over the scenes at both sizes covers no button in the invasion and in technology. On the map it lies over the upper system for its 5 s. **In the strategy pick at 1920x1080 it lies on the upper edge of the cards**; they can be clicked below it.
- Agenda (a vote from an old test run, at both sizes): a long refused action covers no button; it lies over the middle of the head and of the "You vote" line.
- **Not seen:** the relic scene over an open reaction (its layer is unchanged from T-0908).

### Done when, point by point

| Point | State |
|---|---|
| The user accepts it | yes, 2026-12-25 |
| Nothing jumps | skip: buttons at the same height for all three cards (measured again); notice and quick messages move nothing; the time limit has no countdown. A window that opens *again* is a new one and is one to two lines longer (shots 3 and 4) |
| The notice covers no needed button | map, battle, invasion, agenda, technology: none. Strategy pick at 1920x1080: the upper edge of the cards, clickable below it |
| 1920x1080 battle without scrolling | yes, shot 7 |
| Activity in one look | yes, shot 2 |

### Tests

- New: emblem of the player a line is about and the quiet lines (`Log.test.tsx`), names in a sentence (`PlayerNames.test.tsx`), gold only where the game waits (`DecisionColumn.test.tsx`, `battleCenterLayout.test.tsx`), cards keep
  their places on Skip (`ReactionDecision.test.tsx`).
- e2e: grep over `frontend/e2e/**` for everything the new markup touches (`window-slots`, `network-game`, `audit/`, `visual/`): names, roles and `data-` marks are the same, no selector had to change. Not run.

### Anti-vacuity

Six changes undone at once (emblem, quiet lines, names, gold in the panel, gold in the battle, order of the cards), only the T-0909 tests: **8 failed of 8**. Files restored (same hashes), then green in the run below.

Attempt 2, points 1, 2 and 5 undone at once (no `withVariant`; "Fire barrage", "Confirm losses" and the retreat always gold; one copy of the old emblem rule back): **6 failed of 7** T-0909 tests in the three files; the seventh is the
"Roll" button, whose colour was not touched. Files restored (same hashes), then green in the run of Attempt 2.

### QA

- `tsc` clean, `eslint` on all 18 changed ts/tsx files clean. `vitest --maxWorkers=2` over offers, DecisionFrame, styles, GameScreen, ActivityPanel, Notifications, `battleCenterLayout.test.tsx`: 93 files, 783 tests passed.
- Skipped, as asked: build, Playwright, the whole vitest.
- Leftovers removed after reading the diff: the frame tone `window` (it had no look any more; also in `HandReactionPrompts.tsx` and `DevUiPage.tsx`) and a class without a style in `Log.tsx`.

### Attempt 2

Both reviews were right on all six points. The accepted look stays; one thing looks different: with several cards the gold button fills the rest of its row (shots 3, 4 and 7 taken again).

1. *Notes of the variant*: the hover (`Named.tsx`, `findNote`) reads both the exact id and the `<color>` template through `withVariant`.
2. *Gold*: `rollTone` is now `stepTone`; it also colours "Confirm losses" and the only destination in `RetreatCard.tsx`. "Close battle" needed nothing: it is disabled while a reaction is open.
3. *More time*: the heading says ", extended" and the quiet row "Time extended." Both words are always in the text and only unseen before, so nothing can wrap; the limit itself already grows (10 s to 20 s).
4. *Main button*: new `steady` on `DecisionFrame`, set when a reaction has several cards. Before, a long name dropped Play to a second line and moved Skip sideways.
5. *Emblem in a sentence*: one rule in `PlayerTag.module.css` (`--player-emblem`, `--player-align`); the containers of the four copies set the two values. No rule goes by the shape of the markup any more.
6. `tone` of `DecisionFrame` is gone with its attribute, rule and test lines.

Small: a missing card picture leaves no gap; `data-reaction-window` and `data-row` are in the `attributeFilter`; the two baseline entries are removed; "Don't ask me..." is the last element of the footer (new slot `below`), so Tab follows the drawing
and three CSS workarounds went; the texts for `UI_DECISIONS.md` below are corrected. One correction to the review: "finished the tactical action" is a quiet line too (`Log.tsx:22`).

**Measured** at 1920x1080 in the docked battle column (x,y of the left upper corner; page data changed for the time limit and the long names):

| State | +10s | Pass | Skip | Play | height of the reaction |
|---|---|---|---|---|---|
| Morale Boost, before Skip | 777,717 | 834,714 | 898,714 | 960,714 | 428 |
| Skilled Retreat, after Skip | 777,717 | 834,714 | 898,714 | 960,714 | 428 |
| Fighter Prototype, after the second Skip | 777,717 | 834,714 | 898,714 | 960,714 | 428 |
| "Play Courageous to the End" | same row | 834,714 | 898,714 | 960,714 | - |
| the same name in the old layout | same row | 1025,714 | 1089,714 | **943,752** | - |
| Morale Boost, after more time (20 s, extended) | 777,717 | 834,714 | 898,714 | 960,714 | 428 |
| nothing to play, before more time | 1030,418 | 1087,416 | - | - | 149 |
| nothing to play, after more time | 1030,418 | 1087,416 | - | - | 149 |

A label longer than about 25 letters ("Play Strike Wing Ambuscade", only with "+10s" beside it at 1920x1080) ends with three dots; the full name stands above it. The side padding of the button was made 2 px smaller after the last measurement.

QA: `tsc` clean, `eslint` clean on the 24 changed ts/tsx files, vitest over offers, battle, `shared/ui`, styles, ActivityPanel, Notifications, GameScreen and `useDecisionZone.test.tsx`: 167 files, 1507 tests passed (one lint error in the new test of
`useDecisionZone.test.tsx` fixed after that; the file was run again, 8 passed). Not run, as asked: build, Playwright specs. The preview is stopped.

Files new in this round: `ActivityPanel/Named.test.ts`, `PlayerTag/{PlayerTag.module.css,PlayerTag.test.ts}`, `battle/RetreatCard.tsx`, `hooks/{useDecisionZone.ts,useDecisionZone.test.tsx}`, `DecisionFrame/DecisionFrame.test.tsx`, `styles/rawColourBaseline.json`.

Found, not changed: the hover of an agenda (`Named.tsx`, `agendaByAlias`) also reads only the official list, so a PAX agenda shows the official text there.

### For the orchestrator

`docs/UI_DECISIONS.md` is **not changed**: the designer has no permission to edit it. Nothing in it contradicts the new look; two additions, ready to paste.

Section (c), before the "Tickets:" line (add T-0909 to that line):

> Each line reads in one look: the emblem in the margin says who, the sentence what, the smaller line under it the result. The emblem is the player the line is about, also in somebody else's turn. "Everyone passed", declined
> secondaries and "finished the tactical action" are small, grey and without an emblem, unless they bring news; a player's pass for the round is a normal line. A line divides the turns (T-0909, accepted by the user 2026-12-25).

Section (e), a third point under "One notice, every question in the Decisions panel":

> - **Look** (T-0909, accepted by the user 2026-12-25; details in STYLE.md "Notice, Decisions, Activity"): the notice is a quiet, opaque line; in the strategy pick it stands under the heading. The panel is one plate without
>   pulsing or a coloured frame. A reaction shows what happened, all cards in a fixed order, the open card and what a pass means; Skip moves no button. Gold is only on a decision the game waits for: not on a trade offer, not
>   on an optional card, and not on the next step of the battle (roll, Confirm losses, the only retreat) while an answer is awaited.

### Found, not changed

- Sentences of `describeActivity.tsx` (T-0944): "lost 1 action cards"; "resolved Freelancers (3) - Declined."; "+1 Infantry" beside "used Liberate: places 1 infantry on Lodor (1 Infantry)"; "gained Lodor" under "established control"; "- drawn" in the notice of an explored card;
  a played action card reads "discarded Uprising" and not "played Uprising on Bereg".
- The trade row says "Player p2 puts down" (seat name, `TransactionOfferPrompt.tsx`), while its title has the faction.
- Several private messages at once: an interrupted one comes back later, so five came as 2, 4, 5, 4, 3, 2, 1 (`pushNotices`, behaviour of T-0908).
- Agenda at 1920x1080: the name "Oluz Station" on a planet card of the vote breaks into five lines of two or three letters.

### Files

`ActivityPanel/{Named.tsx,Named.module.css}`, new `ActivityPanel/{PlayerNames.tsx,PlayerNames.test.tsx,cardPicture.ts}`, `GameScreen/{Log.tsx,Log.module.css,Log.test.tsx}`, `Notifications/{NoticeBox.tsx,NoticeBox.module.css,NotificationArea.module.css}`,
`offers/{AbilityPrompts.tsx,AbilityPrompts.module.css,DecisionColumn.tsx,DecisionColumn.test.tsx,HandReactionPrompts.tsx,ReactionDecision.tsx,ReactionDecision.module.css,ReactionDecision.test.tsx}`,
`shared/ui/DecisionFrame/{DecisionFrame.tsx,DecisionFrame.module.css,decisionRows.tsx}`, `battle/{BattleCenter.tsx,battleCenterLayout.test.tsx}`, `pages/DevUiPage.tsx`, `ds/STYLE.md`; ticket.
`DecisionColumn.tsx` also changed in T-0922: expect a merge there (here: imports, the ranks, the grip icon).
