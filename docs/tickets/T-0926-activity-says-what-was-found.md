---
id: T-0926
title: Activity on the game screen says what was found, and the card of a map token no longer flickers
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

Activity beside the map says which exploration card was drawn, and every other thing the table should know, without opening the full log. Pointing at an Ingress token shows its lines and its card calmly, wherever on the token the pointer stands.

## Context

Both were reported by the user on 2026-12-25 and reproduced on a copy of the game of that day.

1. **Activity hides the facts.** `frontend/src/domains/game-shell/components/GameScreen/Log.tsx:69` draws only `describeActivity(e.activity, ctx).headline`; the facts are shown only in the full log.
   - An exploration after an invasion has no entry of its own. It lies in the facts of `invasion.establish` (`explore_card`, `card_revealed`, `relic_fragment`), so the column says "Invasion of Lodor - The Winnu established control" and nothing about the Cultural Relic Fragment.
     Since T-0906 a card without a choice resolves itself in the same commit, so this is now the usual case.
   - The same happens to every fact that is not in a headline: a gained relic, an unlocked leader or breakthrough, an ability used inside another step.
   - The backend sends everything already. What counts as news for the table is decided in `frontend/src/domains/game-shell/components/Notifications/notices.ts` (`factCard`, `headlineNews`, `entryDraft`), and "+N in Activity" there promises that Activity has it.
2. **The card covers the token.** `frontend/src/domains/map/components/Token.tsx:166-223`: after 500 ms (`HOVER_DELAY_MS`) the details card opens over the token instead of above it, the pointer is then on the card, `mouseleave` closes it and switches the lines off
   (`clearHovered`), the pointer is on the token again, and so on. Measured in a loop: lines off and on again every 0.7 s, the `mouseleave` goes to the lore paragraph of the card.
   - It happens at UI scale 1.083 (2560x1440, `uiScale.ts`; tried with an overridden window size) and not at 0.85, where the card stands 7 px above the token. So the place of the popover is probably wrong when the root CSS zoom is above 1:
     `frontend/src/ds/overlays.tsx:592-631` (Positioner, `sideOffset`, `collisionPadding`), `frontend/src/shared/ui/SmoothPopover.tsx:88` (`zoom: dropdownScale`). Not proven yet; find the cause first.
   - `SmoothPopover` is used in about 45 places, so a wrong place can show elsewhere too. `frontend/e2e/popover-scale.e2e.ts` covers popovers and scale.
3. **Two older faults of Activity** (backlog, from T-0907):
   - Suffi An copied by Ssruu through an offer reads only "Ssruu is now exhausted": `src/core/offers.py:120` `accept` writes no note of the use, except the combat-start offers (:139).
   - The whole history is described again after every new entry (`ActivityPanel.tsx:91-149`, `useActivityContext.ts:29-56`: a new `players` object defeats `memo(Row)`), so the cost grows with the length of the game. `Log.tsx` describes its 60 lines again on every render too.

Face-down cards stay face down: only facts the viewer's client already has are shown.

## Steps

1. One list says for every fact type of `frontend/src/entities/data/activity.gen.ts` whether the short Activity shows it: `news` or `full log only`. Exhaustive by type, so that a new fact type does not compile without a decision. `notices.ts` and `Log.tsx` read the same list; the notice keeps its own rules on top of it
   (not your own moves, a relic has its scene).
   - News: a revealed or explored card and what became of it (kept, attached, discarded), relic and fragment, action card, leader, breakthrough, used ability, technology, scored objective, law, points, custodians, planet lost or destroyed, unit destroyed outside a battle, a card taken or a queued play.
   - Full log only: payments, trade goods, commodities, command tokens, exhausted and readied cards, passes, reshuffles, set-up placement.
   - The whole table goes into `## Result`; the user reads it there and may move a line.
2. `Log.tsx`: under the headline the news facts of the entry that the headline does not name already, in the sentences of `describeActivity`, with their hover. One entry stays one block. Plain style; the look belongs to T-0909.
3. The exploration line names planet and card, also when several planets are explored in one commit.
4. `Token.tsx` / `overlays.tsx`: the cause of the wrong place is fixed where it is, for all popovers. A card that only informs also never takes the pointer from its token (it has nothing to click), so that a near miss cannot start the loop again.
5. `src/core/offers.py`: the use of a copied agent through an offer writes the same note as every other use, in one central place. A requested deal (54.15) must not say Ssruu.
6. `useActivityContext.ts`, `ActivityPanel.tsx`, `Log.tsx`: an old entry is not described again when a new one arrives.
7. Tests: the entry of an invasion with an explored fragment, an attachment and two planets; the guard over all fact types; a pointer that stays on the token while its card is open; Suffi An through an offer in `tests/factions/test_yssaril.py`; describing is not repeated for old entries.

## Done when

- After an invasion Activity beside the map says who explored what and which card it was, for every player at the table, with the card text on hover.
- Everything the notice tells about others can be read in Activity beside the map.
- At 2560x1440 the pointer rests on the upper, middle and lower part of an Ingress token for 3 s: the lines start once and stay, the card opens once and does not cover the token.
- A client gets no fact it did not get before.
- `## Result` has the table of step 1, the cause of point 2 and `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_visibility.py tests/factions/test_yssaril.py tests/factions/test_flows_yssaril.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/domains/map/components src/ds src/shared/ui
npx vitest --run src/domains/game-shell src/domains/map src/ds src/shared/ui
npm run build
npm run e2e -- popover-scale.e2e.ts
```

## Out of scope

- The look of the lines, of the notice and of the card (T-0909).
- Which facts the engine records, apart from step 5; grouping and folding of the full log.
