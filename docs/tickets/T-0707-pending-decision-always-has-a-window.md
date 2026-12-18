---
id: T-0707
title: A pending decision of the controlled seat always shows a window (T-0574 O6)
status: open
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

When the top bar says the player is "deciding whether to use an ability" or "making a required choice", a
window where they can make that decision is on screen. Today the T-0574 sweep found 7 window keys where the top bar
names the decision and nothing renders, so the player cannot continue the game. High severity.

## Context

- Report: `docs/audit/2026-12-15/WINDOWS_VERIFY.md` finding O6 (and check `window-present`, 7 keys). Shots and
  sidecars live in `fuzz_reports/windows/shots/`; failing sidecars (`"windows": []`):
  `official/pendingOffers-generic-888e1d62__official-mixed-seed2__2560.json`,
  `official/pendingOffers-generic-888e1d62__official-random-seed1__2560.json`,
  `official/pendingWindow-REACTION-05e4ad25__official-mixed-seed2__2560.json`,
  `pax/pendingOffers-research-pendingWindow-REACTION-52ac00cf__pax-mixed-seed2__2560.json`. List the other 3 keys
  with `rg -l '"window-present"' fuzz_reports/windows/shots --glob '*__2560.json'` and read their `checks`.
- Top-bar text is backend-generated: `src/core/actor.py:338-343` (`_offer_waits`) adds a `decide` wait for every
  pending offer, unfiltered. Frontend consumer: `frontend/src/domains/network/TurnStatusChip.tsx:23-83`,
  `frontend/src/domains/network/waitReasons.ts:25-68`.
- The decision UI is filtered on the frontend:
  - `frontend/src/domains/offers/AbilityPrompts.tsx:111-379` (`DecisionCenter`): `mySeat` `:133`, `showAll` `:136`,
    battle-handled ids `:141-142`, research offers go to `OfferCard` outside the column `:143,251`, `useAfterDice`
    `:208-212`, `yielded` to a phase window `:226-231`, pill `:241,252-274`, column portal gate `:277-352`.
  - `frontend/src/domains/offers/OffersModal.tsx:274-285` (`decisionOffersForPlayer`, returns `[]` when no seat and
    not `showAll`), `:293-321` (`useDecisionOffers`, `pendingOffers` gate + `/bot/offers` fetch, `useOffers.ts:51-61`).
  - `frontend/src/domains/offers/DecisionColumn.tsx`: `hidden={empty}` `:138`, collapse while another window is
    open `:42-68,118,188`.
  - REACTION windows without a `reactionPause` have no component: `ReactionPauseBanner.tsx:111` returns `null`;
    `GameStatePanel.tsx:735-757,798-810` only labels it.
- Hypotheses to confirm on the real saves (do not assume): (1) seat mismatch - the sweep seat vs `offer.player_id`;
  (2) research offer whose `ResearchOfferOverlay` is gated off (`offerReady`, blocking scene); (3)
  `pendingWindow=REACTION` with an empty `reactionPause` -> no surface at all; (4) `/bot/offers` returns
  nothing for an offer listed in `pendingOffers`.
- Related bot stall: `fuzz_reports/pax/fuzz_mixed_seed2.json` is the same game as the PAX O6 shot (REACTION window +
  another seat's offer, see T-0715). Do not fix the backend here; if the cause is backend data, stop and record it.
- Sweep check: `frontend/e2e/audit/windows.audit.ts:1427-1434` (`window-present`), markers `:246-253`,
  `markerFor` comments `:1097-1101`.
- Rule: every player-usable component pops up automatically (AGENTS.md, Frontend conventions). Tests query by
  ARIA role.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`; `src/entities/lookup/relics.test.ts:66` fails until
  the user finishes (expected, not yours).

## Steps

1. Load each of the 7 saves in the dev UI as the sweep seat (or read the save + `/bot/offers` + web-data) and write
   the real cause per key in `## Result` before changing code.
2. Fix the frontend gate(s) so every case shows a decision surface: an offer row in the Decisions column, the
   research overlay, or a REACTION surface. Prefer one rule in `AbilityPrompts.tsx` / `OffersModal.tsx` over
   per-key patches. A REACTION `pendingWindow` for the controlled seat with no `reactionPause` gets a visible pass /
   respond surface reusing the existing reaction banner (`ReactionBannerShell`) - no new look.
3. If a surface may legitimately be hidden (yielded to a phase window, minimized), the pill stays visible, so the
   player still sees and opens it; assert this.
4. Tests: `frontend/src/domains/offers/DecisionColumn.test.tsx` / `+frontend/src/domains/offers/decisionVisible.test.tsx`
   - one case per real cause from step 1 (web-data fixture -> a `getByRole` region/button exists).
5. Narrow sweep on the 7 keys (QA) and paste the `window-present` verdicts in `## Result`.

## Done when

- All 7 keys have a decision surface at 1366, 1920 and 2560 (`window-present` green in their sidecars).
- New vitest cases fail with the fix reverted (Anti-vacuity) and pass with it.
- No change to `src/core/actor.py` wait texts.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/game-shell
npx vitest --run src/domains/offers src/domains/network src/domains/game-shell
$env:AUDIT_ONLY="888e1d62,05e4ad25,52ac00cf"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Add the other 3 key hashes from step 1 to `AUDIT_ONLY`. Back up `fuzz_reports/windows/shots/catalogue.json` before
the narrowed run and restore it after (a narrowed run rewrites its counts).

## Out of scope

- Backend (`src/core`, `src/engine`); the bot deadlock is T-0715.
- Visual redesign of the Decisions column (designer).
- `frontend/src/entities/lore/**`.
