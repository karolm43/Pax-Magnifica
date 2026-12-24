---
id: T-0908
title: One notice says what happened, every reaction is asked in the Decisions panel
status: open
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
