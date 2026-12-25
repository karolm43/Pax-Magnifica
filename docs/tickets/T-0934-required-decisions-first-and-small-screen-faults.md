---
id: T-0934
title: Required decisions come first, and small faults of the agenda, objectives, battle and expedition screens
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

When several decisions wait, the one the player must answer is open first. Under Representative Government a seat shows one vote. In a PAX game every objective shows the text that belongs to its number. The score track adds up also after a lost point, and
an eliminated player is marked as eliminated. A volley in a battle is not lost when the window is hidden, and what cannot be clicked in the expedition window looks that way.

## Context

From the backlog; the order of decisions is the user's decision of 2026-12-25. All points were read in the code on 2026-12-25; check the line numbers first.

1. **Order.** Between kinds of decisions the panel already follows `docs/UI_DECISIONS.md` (e) (`DecisionColumn.tsx:46-50`, `openRow` in `decisionRows.tsx:57`). Inside the offers it does not: `useDecisionOffers` (`frontend/src/domains/offers/OffersModal.tsx:398`)
   keeps the server's order and shows only the first, so a required offer (`mandatory`, `src/core/offers.py:69`) can hide behind "+N". A research offer deliberately comes last, because abilities "before you pay" must come before it.
2. **One vote.** `voterSeats` and `availableBallotVotes` (`frontend/src/domains/agenda/agendaView.ts:53`, `:212`) ignore `singleVote`; `ballotVotes` (`:201`) reads it.
3. **PAX text.** `ObjectiveTable.tsx:134` and `ObjectiveDetailsCard.tsx:73` take the official text from the raw list, while threshold and progress come from the PAX card. `getPublicObjective` (`entities/lookup/publicObjectives.ts:7`) knows the variant.
4. **Lost points.** `src/api/web_points.py:277` drops a negative sum (Mutiny, Political Censure), so the tiles of the race do not add up to the score. `ObjectiveTable.tsx:176` already has `LostBadge`.
5. **Eliminated.** `src/api/web_players.py:499` always sends `False`; the state has `eliminated_players`. Readers: `Seats.tsx:79`, `commanderTips.ts:45`.
6. **Deck search.** `frontend/src/shared/ui/CardbackModal.tsx:38` opens a searched agenda, relic or objective pile only with `browseDecks`; `DeckInspector.tsx:183` opens a discard pile also without it.
7. **Battle.** Hiding the window removes `Battlefield`; the queue of waiting volleys (`useBattleFx.ts:329`) dies with it, and on return `seen` starts at the current length (`:464`). `DiceTray.tsx:124` repaints about 33 times a second while hits glow.
8. **Portraits.** A faction without its own portrait asks for four files that do not exist first (`FactionBackdrop.tsx:39`, `factionLore.ts:1929`). No official faction is affected.
9. **Expedition.** `.cardPick` in `ThundersEdge.module.css:87` has no `:disabled` look.
10. **No error sound.** `postRaw` in `frontend/src/api/useBoardEditor.ts:27` shows the message of a refusal without the `error` sound that every other refusal has (`main.tsx:56`).

## Steps

1. `OffersModal.tsx`: required offers first, then the others, research last as today, the server's order inside each group. A decision the player is already filling in does not jump away when a new one arrives. Add the rule to `docs/UI_DECISIONS.md` (e).
2. `agendaView.ts`: one shared reading of `singleVote` for seats, chamber and ballot.
3. Every place that shows the text of a public or secret objective goes through the variant-aware lookup; search for more places than the two above.
4. `src/api/web_points.py` and the race: a lost point is a visible entry, so the tiles add up to the score. Reuse `LostBadge`. Look only as far as it needs to be readable; the page belongs to the designer.
5. `src/api/web_players.py`: `eliminated` from the state. Check what the two readers then show in a real elimination.
6. `CardbackModal.tsx`: a public pile opens for a search as in `DeckInspector`; a face-down deck stays closed.
7. `useBattleFx.ts`: a waiting volley is played once after the window comes back; volleys that already ran are not repeated. `DiceTray.tsx`: at most one repaint in 60 ms at rest.
8. `FactionBackdrop.tsx`: no request for a file that is known not to exist. Points 9 and 10 with the styles and sounds that exist.
9. A vitest or pytest case for every point.

## Done when

- Two optional offers and then a required one: the required one is open. With a research offer beside them the abilities still come first.
- Representative Government: every seat and the chamber count one vote per voting player.
- A PAX game: no objective row or card shows the official text beside a PAX number; an official game is unchanged.
- A player with Mutiny "Against": the tiles add up to the score.
- A battle window hidden during a waiting volley and opened again plays that volley once.
- `## Result` has the list of risk cases and `### Anti-vacuity`; at most two final shots (Decisions panel, race with a lost point).

## QA

```bash
uv run pytest -q tests/test_web_points.py tests/test_offers.py
uv run ruff check src/api
uv run mypy src/api
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains src/shared src/api src/entities
npx vitest --run src/domains/offers src/domains/agenda src/domains/objectives src/domains/cards src/domains/battle src/domains/thunders-edge src/domains/setup src/shared src/api
npx playwright test e2e/window-slots.e2e.ts
```

## Out of scope

- The look of the Decisions panel (T-0909) and of the Objectives page (T-0925), the transaction (T-0866), relics in battle (T-0891 to T-0893).
