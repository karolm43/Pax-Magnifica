---
id: T-0866
title: Game screen rebuilt on the chosen prototype variant, including the new Trades view
status: blocked
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The real game screen looks like the variant the user picked in T-0865: smaller and calm at 2560x1440, symmetric,
nothing overlaps, strategy card pick centred, emblem and VP on one axis, and the trade window replaced by the full-screen
Trades view from `docs/plans/trades-rework.md`. One block, not many small tickets.

## Context

- User decisions 2026-12-21: free hand everywhere, hand dock to the `c588879c` look below; primary resolution 2560x1440; "nie testujmy
  aż tak dokładnie" - judge by eye on shots, no pixel-measuring tests.
- Style reference (user 2026-12-21): main menu, player panels under the map, the map. Every surface follows that
  style so the screen reads as one piece; record the shared surface / border / type / spacing tokens in
  `frontend/src/ds/STYLE.md` and use them instead of per-component values.
- Chosen variant: **filled in by the director after the user's pick in T-0865** (branch `prototype/game-screen`).
- Trades view logic comes from T-0864 (requests on the partner side, counter-offer, promises as debt tokens); this
  ticket owns the look and replaces `TradingTable.tsx`, `TransactionModal.tsx`, `transactionItems.tsx`,
  `TransactionModal.module.css` presentation. Same component in the action phase, agenda (`CouncilWindow.tsx:272-295`),
  Trade primary step 3 (`domains/strategy/cards/Trade.tsx:113-125`) and the auto prompt (`TransactionOfferPrompt.tsx`).
- Hand dock: rebuilt to the `c588879c` (2026-11-29) look, shot `docs/plans/ref/hand-dock-2026-11-29-c588879c.png` -
  framed tiles with the whole card back (not cropped; cause of the crop: `0328a3ee` shortened `.fan .card` to 124 px at
  78 px width, `BottomHandDock.module.css:313-330`), bold name, lock + timing line. Every tab uses that tile look
  except Techs (T-0856 tiles stay).
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/styles/zIndexVariables.css`, 12 px floor at the chosen scale,
  tests by ARIA role, `frontend/src/ds/STYLE.md` updated to the new system, `frontend/e2e/window-slots.e2e.ts` green.
- No behaviour, request or backend changes; anything needing logic goes to `## Result` for the director.

## Steps

1. Port the chosen variant into the real components (delete what the variant removes).
2. Trades view look on top of the T-0864 logic; old modal look removed.
3. Update selectors in vitest and `frontend/e2e/**` broken by markup changes.
4. Shots at 2560x1440 (+ one 1920x1080 overlap check) of the same states as T-0865 in `## Result`; the user approves.

## Done when

- The user accepts the shots; tsc, eslint, vitest, build and `window-slots.e2e.ts` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts
```

## Out of scope

- Behaviour and flow, backend, main menu / lobby (T-0838), map hex art, the Techs tab tiles.

## Question

User verdict on T-0865 (2026-12-21, orchestrator session, Polish): "szczerze żaden; okno handlu spoko, ale wolałbym
mniejsze karty, trochę jak w TI online, mniej przewijania; reszty niech nie rusza, chyba że coś chce tylko delikatnie
podszlifować; ogólnie odwalił maniane, spalił tylko tokeny, nic nie zrobił; odsyłamy to do directora i niech on myśli".

Meaning for the director:
- None of the variants A Inbox / B Bridge / C Orbit is picked; the whole-screen layout rebuild as planned is dropped.
- The Trades view mock (`prototype/game-screen`, `b-transaction.png` / `a-transaction.png`) is OK, but with smaller
  promissory note cards (TI online style) and less scrolling.
- The rest of the game screen stays as it is on main; at most gentle polish.
- Director: rewrite this ticket (likely: Trades view look only on top of T-0864, compact note cards, plus an optional
  small polish list) before any designer runs it.
