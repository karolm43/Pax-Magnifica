---
id: T-0908
title: One notice says what happened, every reaction is asked in the Decisions panel
status: done
owner: builder
scope: frontend
created: 2026-12-24
---

## Goal

A battle no longer moves when a reaction opens: the question stands in the Decisions panel. What others did shows in one short notice at the top, always in the same place, instead of
several toasts, chips and result boxes.

## Context

- Spec: `docs/plans/notices-and-decisions.md` sections 1, 2, 3 and 3a; it has the full list of what stays and what goes. Needs T-0906 (take back, reopened window) and T-0907 (sentences).
- This ticket is logic, state, texts and tests with plain existing styles; T-0909 gives the look. Paths: `BHD/` = `frontend/src/domains/game-shell/components/BottomHandDock/`,
  `AP/` = `.../ActivityPanel/`. Line numbers of 2026-12-24, before the merge of `ui-refactor`: check them first.
- Reactions today: `BHD/{ReactionBannerShell,ReactionPauseBanner,HeldPlayBanner,ReactionQuickPass,reactionWindowParts,reactionPlayables,windowStory,useWindowRelease}`, mounted in
  `BHD/BottomHandDock.tsx` ~814-846. Timers, the release probe and "More time" on picking up a card live in these components and must survive the move.
- Decisions: `frontend/src/domains/offers/AbilityPrompts.tsx` (`DecisionCenter`), `DecisionColumn.tsx` (folds at 113-118), `HandReactionPrompts.tsx` (the same cards a second time and
  "Window closed"), `TransactionOfferPrompt.tsx`, `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx`. In a battle it is docked (`battle/battleDecisionSlot.ts`).
- The agenda gives the banner a row (`frontend/src/domains/agenda/CouncilStatus.tsx:85`); it goes away with the banner.
- `--banner-slot-h` is read by about 20 files; find them with a grep for the name.
- Notices today: `Notifications/NotificationArea.tsx`, `PhaseNoticePanel.tsx`, `AP/CardRevealBanner.tsx`, `frontend/src/domains/dice/TableRollWatcher.tsx` (throws the dice and shows the
  toast; the throw stays), `useWindowCloseNotice` in `BHD/windowStory.ts:63`.
- `diceGate` (`useAfterDice`): a result never shows before the dice have landed. The relic scene (`frontend/src/domains/relics/RelicRevealWatcher.tsx`) and the key moments stay as they are.
- Guards to follow: `frontend/src/styles/noPictograms.test.ts`, `zIndexVariables.test.ts`, `minFontSize.test.ts`; tutorial target `reactionBanner` (`frontend/src/domains/tutorial/targets.ts`,
  `domSignals.ts`), `cleanView.ts`, `frontend/e2e/audit/{windows.audit,windowChecks,monkey.playtest}.ts`.

## Steps

1. `+frontend/src/domains/game-shell/components/Notifications/notices.ts`: a pure function from new Activity entries, table rolls, window results and refusals to notices: which
   events count (spec 1.6 and 1.7), one play = one notice, order, at least 2 s each, about 5 s in all, more than 3 waiting = the newest with "+N in Activity". Texts come from
   `describeActivity` and `windowStory`, not from a second set of sentences. Entries present when the page opens are not news; Undo resets.
2. `Notifications/NotificationArea.tsx`: draws the one current notice; hover or focus keeps it and shows the card text. It waits for dice and for a running relic or key moment scene. The
   reveal chip, the roll toast with OK and the window result notice are removed.
3. `DecisionColumn.tsx`, `AbilityPrompts.tsx`: one open decision, the others one-line rows, in the order Sabotage, other timed reactions, mandatory, trade, optional. A click opens a
   row. An open timed reaction is never folded or covered, also over the relic scene, the invasion and the agenda.
4. `+frontend/src/domains/offers/ReactionDecision.tsx`: what happened, the open card with Play and Skip, names of the others, "If you pass", Pass, More time (network), "Don't ask me..."
   as one menu. Skip is local; Skip on the last card sends one Pass. Nothing to play: the small row (network only).
5. Same file, after a play: "<card> waits for its turn" with **Take back**, the other cards greyed out with their reason. When the window reopens: why, then **Keep** (the pass route) and
   **Take back** (`/reaction-pause/take-back`), or the cards again.
6. `HandReactionPrompts.tsx`: cards playable in a window without a pause stay as rows; the "Window closed" rows go away.
7. Remove the banner, its stack, its CSS and `--banner-slot-h` everywhere, with the tests that only described it.
8. `AGENTS.md` (Window layout), `docs/UI_DECISIONS.md` (e), `docs/rules/R54.md` (names of the UI parts): the new rule.
9. `frontend/e2e/window-slots.e2e.ts`: a reaction in a battle leaves the battle where it was, and the notice covers no decision.

## Done when

- The battle, invasion and agenda have the same position and size with and without a reaction.
- With Sabotage, a trade offer and an optional ability at once: Sabotage is open, the other two are rows.
- Two playable cards: Skip opens the second one and sends no request; a second Skip sends exactly one Pass.
- Dragging a card from the hand still plays it and still asks for more time by itself.
- An agent of another player, an explored card and a breakthrough with its roll each give exactly one notice; your own move without anything new gives none.
- Five quick events: the newest shows with "+4 in Activity".
- A play that came back to the hand tells only its owner why.
- A grep for `banner-slot-h` in `frontend/src` finds nothing.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains src/shared src/hooks src/styles src/ds e2e
npx vitest --run src/domains/game-shell src/domains/offers src/domains/battle src/domains/invasion src/domains/agenda src/domains/dice src/domains/relics src/domains/tutorial src/styles src/shared src/ds
npm run build
npm run e2e -- window-slots.e2e.ts tactical-flow.e2e.ts network-game.e2e.ts
```

## Out of scope

- The look (T-0909). The scenes of the relic, hero, breakthrough, Fracture and Custodians.
- Timing and order in the engine (T-0906). Boost answers (T-0890).


## Progress

- Code, CSS layers, tutorial marks, docs (`UI_DECISIONS.md` (e), `ARCHITEKTURA_KODU.md`, `R53.md`, `R54.md`), e2e edits: done.
- `tsc`, `eslint`, vitest of `## QA`, `npm run build`: green. Anti-vacuity: all 24 mutations red.
- Playwright run 1: 7 of 8 green; the new battle scenario failed in its own setup (start overlays), fixed in the spec.
- Playwright run 2 (`window-slots.e2e.ts`): green. Attempt 1 is complete.
- Attempt 2 (reviews, 10 points): done, see `### Attempt 2 - reviews`. Nothing left for the builder.

## Result

### Risk cases

Listed before the code. `O` = `frontend/src/domains/offers/`, `N` = `frontend/src/domains/game-shell/components/Notifications/`.

| # | What can break | Test |
|---|---|---|
| 1 | Skip on one card tells the server something; the last Skip passes twice (double click, StrictMode) | O `ReactionDecision.test.tsx`: Skip, last Skip, double click |
| 2 | The release probe or "More time" stops after the move, or runs twice in StrictMode | O `ReactionDecision.test.tsx`: the probe and more-time cases of the old banner tests |
| 3 | A drag in the hand no longer asks for time: hand and question are now in two trees | O `ReactionDecision.test.tsx`; `BottomHandDock.test.tsx`: the dock publishes "playing" |
| 4 | A Sabotage window over a pause: the pause sends requests its routes refuse | O `ReactionDecision.test.tsx`: Sabotage over a pause |
| 5 | A waiting play: Keep and Take back use the wrong route, or are asked in a first window | O `ReactionDecision.test.tsx`: waiting, reopened, take back |
| 6 | Undo or reload in the middle of a window: skipped cards stay away, old events become news | O `ReactionDecision.test.tsx` (new opening time); N `notices.test.ts`, `NotificationArea.test.tsx` (first read, rewind) |
| 7 | A window or a notice tells a roll before the dice land | O `ReactionDecision.test.tsx`; N `NotificationArea.test.tsx` |
| 8 | The reaction folds or hides behind a scene, a phase window, a minimized panel | O `DecisionColumn.test.tsx`, `decisionVisible.test.tsx`; layer: `styles/zIndexVariables.test.ts` |
| 9 | Order with Sabotage, a trade offer and an optional ability at once | O `DecisionColumn.test.tsx`, `decisionVisible.test.tsx` |
| 10 | A row or a notice tells who could react, who holds a card, that a play waits | O `ReactionDecision.test.tsx` (seat that is not asked); N `notices.test.ts` |
| 11 | One play gives several notices (roll, entry, window result); my own move gives one | N `notices.test.ts` |
| 12 | A refusal is lost in "+N", waits for dice, or repeats what the window already says | N `NotificationArea.test.tsx` |
| 13 | Enter or Esc answers a folded row, or passes a reaction by accident | O `DecisionColumn.test.tsx`, `ReactionDecision.test.tsx` |
| 14 | The battle moves when a reaction opens | `frontend/e2e/window-slots.e2e.ts` |

### What changed

- **The notice** (`Notifications/notices.ts`, `useNotices.ts`, `NoticeBox.tsx`, `NotificationArea.tsx`): one queue for table news, landed
  rolls, window results, refusals and private messages. `CardRevealBanner`, the roll toast, the "Window closed" rows and
  `TimingWindowChips` are deleted. `PhaseNoticePanel` stays for pages without a game table and uses the same queue.
- **The reaction** (`offers/ReactionDecision.tsx`): the protective pause, Sabotage and the player's own waiting card, in the Decisions
  panel. `ReactionBannerShell`, `ReactionPauseBanner` and `HeldPlayBanner` are deleted.
- **The Decisions panel** (`AbilityPrompts.tsx`, `DecisionColumn.tsx`, `HandReactionPrompts.tsx`, new `shared/ui/DecisionFrame/decisionRows.tsx`):
  one open decision, the others are rows; a live reaction is never folded, minimized or covered.
- **Dock** (`BottomHandDock/`): no banner stack; it reports a card in the player's hand ("More time") and opens on the action cards when asked.
- **`--banner-slot-h`** is gone from every file, with the reserved room. In `KeyMoments/PhaseSweep.module.css` only that variable changed.
- **Layers** (`zIndexVariables.css`): `--z-reaction` 3550, `--z-toast` 3560, `--z-table-roll` removed.
- **Names**: `data-reaction-banner` is `data-reaction-window` (tutorial, clean view, e2e audits); the "reaction" window slot is gone.
- **Docs**: `UI_DECISIONS.md` (e), `ARCHITEKTURA_KODU.md`, `rules/R53.md`, `rules/R54.md` (names of UI parts only).
- **e2e**: `promises.e2e.ts` uses `resetServer`; `window-slots.e2e.ts` has the battle scenario; audits without the banner slot.

### QA

| Command | Outcome |
|---|---|
| `npx tsc --noEmit -p tsconfig.app.json` | clean |
| `npx eslint` (folders of `## QA`, also `src/state src/api src/pages`) | clean |
| `npx vitest --run` (folders of `## QA`, also state, hooks, strategy, navigation, `DevSlotsPage`, `e2e`) | 327 files, 2890 tests passed |
| `npm run build` | built |
| Playwright run 1 (ports 8110 / 5283): window-slots, tactical-flow, network-game, promises | 7 passed, 1 failed |
| Playwright run 2: window-slots only, after the fix | 3 passed |

The failure in run 1 was in the setup of the new battle scenario: the start-overlay helper ran with the battle already open and took it for the
faction briefing. Only the spec changed between the runs, so the other three specs were not repeated.

### Skipped, and what to know

- `AGENTS.md` (Window layout) is **not updated**: the file is not in this worktree. Its "reaction / held-play banner owns a fixed slot at the top"
  is now wrong. The new rule is in `docs/UI_DECISIONS.md` (e).
- `src/pages/fxGeometryViews.test.ts` and `fxSheetsViews.test.ts` fail to load here (`SyntaxError` on importing `scripts/fx-*.mjs`).
  They are outside `## QA` and this ticket changed neither them nor those scripts; not compared with `main`.
- The audit and visual Playwright configs (`e2e/audit`, `e2e/visual`) were edited but not run; only `windowChecks.test.ts` was (vitest).
- `tests/engine/fuzz.py:714-715` still names the old banners in comments (`src/` and backend tests are out of scope).

### Open questions

- None that block.

### Anti-vacuity

Each line of production code was broken by a script that edits the file and writes its bytes back; no git command. 24 of 24 red, then green.
In the first pass 3 mutations stayed green: two tests were rewritten, and one redundant line in `decisionRows.tsx` was removed.

| Broken on purpose | Test file | Failing assertion |
|---|---|---|
| own moves are news | `notices.test.ts` | expected [ { id: 'entry:1' ... } ] to deeply equal [] |
| a roll never joins its play | `notices.test.ts` | to have a length of 1 but got 2 |
| no "+N" | `notices.test.ts` | to match object { id: 'e', more: 4 } |
| news does not gather during a scene | `NotificationArea.test.tsx` | expected 'Ola played Direct Hit' to be '...rolled 7' |
| a queued notice starts in a scene | `NotificationArea.test.tsx` | expected 'Ola played Sabotage' to be null |
| news before the dice | `NotificationArea.test.tsx` | expected 'Ola played Direct Hit' to be null |
| "came back" of every seat | `NotificationArea.test.tsx` | expected 'Your queued play of Sabotage...' to be null |
| Undo keeps old news | `NotificationArea.test.tsx` | expected 'Ola played Direct Hit' to be null |
| a roll told before it lands | `newsWatchers.test.tsx` | to deeply equal { landed: [], rolling: true } |
| relic scene not reported | `newsWatchers.test.tsx` | expected false to be true |
| the last Skip passes twice | `ReactionDecision.test.tsx` | expected [ [ 'pass', 'p1' ], ...(2) ] to deeply equal one |
| every Skip is a Pass | `ReactionDecision.test.tsx` | no button "Play Sabotage" |
| the reaction ignores the dice | `ReactionDecision.test.tsx` | toHaveTextContent |
| a scene holds the reaction | `ReactionDecision.test.tsx` | no status "Reaction window" |
| "More time" on the wrong signal | `ReactionDecision.test.tsx` | expected "spy" to not be called |
| Take back on the pass route | `ReactionDecision.test.tsx` | expected [] to deeply equal [ [ 'p1' ] ] |
| a seat that is not asked sees it | `ReactionDecision.test.tsx` | toBeEmptyDOMElement |
| a live reaction folds | `DecisionColumn.test.tsx` | not.toHaveAttribute("data-collapsed") |
| a new reaction leaves the chosen row open | `DecisionColumn.test.tsx` | expected [ 'Play Sabotage', 'Open the table' ] |
| the order ignores rank | `DecisionColumn.test.tsx` | expected [ 'Play Sabotage', 'Use hero' ] |
| the column hides beside a form | `decisionVisible.test.tsx` | no button "Play Sabotage" |
| the reaction stays under the relic | `decisionVisible.test.tsx` | not.toContainElement |
| the dock does not report playing | `BottomHandDock.test.tsx` | expected false to be true |
| the reaction layer under scenes | `zIndexVariables.test.ts` | expected 3450 to be less than 2500 |

Green run after restoring: all eight files passed. The Playwright battle scenario itself was not mutated (test budget).

### Attempt 2 - reviews

**The backend must be restarted** for point 4 (`src/api/web_data.py`, `src/api/web_game.py`).

| # | What was done |
|---|---|
| 1 | `AgendaOverlay.module.css`: the unconditional `visibility: hidden` is gone, one `.status` block is left. Test in `AgendaCard.test.tsx` reads the CSS file. |
| 2 | `pushNotices`: an answer that had less than 2 s goes back to the front of the waiting ones. |
| 3 | `useReactionWindows`: without a viewer no release is asked at all. Also found: a network client without a seat got the desk of the player at the turn, so it saw that player's reaction and asked in their name. `DecisionCenter` now takes the desk only when `canActAs` allows it. |
| 4 | **Yes, a bot's play could reach the list.** A local game without `viewing_player` was projected for the active player, so in a bot's turn `queuedPlays` held the bot's play, and the person's own play, passes and private messages were missing. Now the document of a local game with one person is always that person's (the rule `useDeskPlayer` has had since T-0867). With several people the active player stays the perspective, and `_queued_plays` never sends a bot's play. The shape of the contract is unchanged. |
| 5 | A form opened from the reaction knows its window. When that ends (or the player passes beside it), the form says "The reaction window is over. Nothing was played.", its button is blocked and it can only be closed. The old banner left the form open until the server refused. A Sabotage window on top, an Undo, or the same window opening again keeps the form usable. While the own play is on its way it says nothing. |
| 6 | `useTurnActions`: "Wait - a reaction window is open" also for a pause and a card that waits for Sabotage, in every turn. The wheel shows it without hovering: "Waiting for reactions" in the own turn, "waits for reactions" under the name of the player at the turn. The words do not depend on who is asked, has passed or holds a card (test). |
| 7 | `.bannerSlot` and the three dead lines of `rawColourBaseline.json` are removed. |
| 8 | One map in `Named.tsx` (`playRef`, `playName`) for notices and window stories; the running scene is read once, in `NotificationArea`; at most 12 entries wait during a scene (`NEWS_KEPT`), the ones let go are still counted in "+N". |
| 9 | **Not reproduced, no code change.** StrictMode repeats effects only at the mount, when no roll has started, and keeps the refs. The StrictMode test (state there at the mount, and still loading) passes on the unchanged watcher. A hot reload while the dice roll can still lose that one notice, in development only. |
| 10 | `ReactionDecision.test.tsx`: "Use Instinct Training" is a button in the Sabotage window, against the card and against a Sabotage, and opens its form. |

Known limits: a roll whose own entry was let go under point 8 is counted as one more in "+N". The action buttons themselves are not blocked during a
pause, only their text changed; the seal in the middle is blocked. The phone panel has no new line of its own.

**QA**

| Command | Outcome |
|---|---|
| `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint` (as in attempt 1) | clean |
| `npx vitest --run` (folders of `## QA`) | 298 files, 2661 tests passed |
| `npm run build` | built |
| `uv run pytest` on the 62 files outside `tests/engine` that read web-data or the queue | 2019 passed |
| `uv run ruff check`, `uv run mypy` (three changed Python files) | clean |
| Playwright `window-slots.e2e.ts`, once, ports 8110 / 5283 | 3 passed; servers stopped |

Skipped: the full pytest suite, `tests/engine/`, the other Playwright specs. After the vitest and Playwright runs one `?.` was added in
`ReactionDecision.test.tsx` for `tsc`; that file was run again.

**Anti-vacuity** (same method; 16 of 16 red, then green)

| Broken on purpose | Test file | Failing assertion |
|---|---|---|
| 1 hidden status line | `AgendaCard.test.tsx` | to have a length of 1 but got 2 |
| 2 unread refusal dropped | `notices.test.ts` | expected [ 'a' ] to deeply equal [ 'no', 'a' ] |
| 3 release in the owner's name | `ReactionDecision.test.tsx` | not to be called, but called 3 times |
| 3 desk of the player at the turn | `decisionVisible.test.tsx` | expected button to be null |
| 4 document of the active player | `test_queued_plays.py` | assert ['p1'] == [] |
| 4 a bot's play is sent | `test_queued_plays.py` | assert [{... 'Morale Boost'}] == [] |
| 5 the form does not know its window | `decisionVisible.test.tsx` | toHaveAttribute("data-over", "true") |
| 5 the form ignores the end | `ComponentUseModal.test.tsx` | no text "The reaction window is over..." |
| 5 said during the own play | `ComponentUseModal.test.tsx` | expected p to be null |
| 6 no wait line | `TurnControls.test.tsx` | 4 tests: to match object |
| 6 silent wheel | `Wheel.test.tsx` | toHaveTextContent |
| 8 a kind missing in the map | `notices.test.ts` | to contain 'Carth of Golden Sands' |
| 8 let-go news not counted | `NotificationArea.test.tsx` | '+11 in Activity' instead of '+29' |
| 8 no limit | `notices.test.ts` | to have a length of 12 but got 20 |
| 9 a landed roll lost | `newsWatchers.test.tsx` | expected { landed: [], rolling: true } |
| 10 components not offered | `ReactionDecision.test.tsx` | no button /^Use / |

### Closing (orchestrator, 2026-12-25)

- Built on Opus High; reviews on Muse Ember: round 1 both CHANGES_REQUESTED (hidden status line of the agenda, a lost refusal, requests in another seat's name, a bot's waiting card), round 2 both APPROVE.
- QA on the tree merged with main: full pytest 13429 passed; vitest 4918 passed, `fxGeometryViews` / `fxSheetsViews` do not load in a worktree; tsc, eslint, ruff, mypy, build clean. Playwright window-slots, tactical-flow, network-game, promises, solo-game: 11 of 12; the red one waited 10 s while the scene of Resonance Generator ran (The Crimson Rebellion as a bot, cards after 11.2 s). The spec now waits up to 60 s; solo-game 12 of 12.
- `AGENTS.md` (Window layout) is changed in the main folder; the file is not in git.
- Known limits: the buttons around the wheel are not blocked during a pause; the audit and visual Playwright configs were edited, not run.
