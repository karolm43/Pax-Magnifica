---
id: T-0707
title: A pending decision of the controlled seat always shows a window (T-0574 O6)
status: done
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

## Result

### Step 1 diagnosis (written before any code change)

Red `window-present` keys in the run-2 sidecars (mtime 2026-12-18 after 12:00) are 8 offer/reaction
keys, not 6/7: `888e1d62`, `05e4ad25`, `52ac00cf`, `551bb06c`, `6186086c`, `799e9703`, `bd208f04`,
`efcf8ef3` (plus `transactionTables` `c4e9b1ea`, which is finding O7 / T-0719 and out of scope here).
The run-2 screenshots for all of them show the header as **`Test mode · controlling`** and the top bar
as `Your move - <faction> deciding whether to use an ability` / `making a required choice`: the sweep
server answered `/network/me` with `{network: true, host: true, player_id: null}` and the wait chip
rendered in `controlAll` mode (`waitReasons.ts:32`). In that mode:

- `AbilityPrompts.tsx:133-136` sets `mySeat = me.player_id ?? ""` (`""`) and
  `showAll = me !== undefined && !me.network` (`false`).
- `OffersModal.tsx:280` (`decisionOffersForPlayer`) returns `[]` when `!showAll && !forPlayer`, so
  `useDecisionOffers` gives `{first: null, queued: 0}` even though `gameState.pendingOffers` and
  `GET /bot/offers` both contain the offer. The Decisions column is `hidden` (empty), no
  `DecisionFrame`, and no `ResearchOfferOverlay` (`offer.first` is null).
- `GameStatePanel.tsx:786-790` repeats the same gate, so a REACTION window panel says
  `Waiting for <name>.` while the top bar says that seat is deciding.
- `ReactionPauseBanner.tsx:111` returns `null` whenever `reactionPause` is null, so a
  `pendingWindow.windowType === "REACTION"` without a pause has no `ReactionBannerShell` surface.

Checked against the real saves via a seeded e2e backend (`/network/me`, `/web-data`, `/bot/offers`):
offers are present in every one of these saves and the backend data is fine; `offerReady`/blocking
scene is not the cause (in a fresh local-mode run the research overlay renders in ~2 s). Per key:

| key (hash) | saves / seat | state | cause |
|---|---|---|---|
| `pendingOffers=generic` (`888e1d62`) | official random-seed1 p4; official mixed-seed2 p3 | p4 offers `of15`/`of16` Self-Assembly Routines (optional), no window; mixed-seed2 has `of21` Viscount Unlenn + `active_combat` | test-mode gate hides the offers; random-seed1 has no other window -> `[]`. mixed-seed2's sidecar is green only because the Space combat overlay is a window; its offer is equally hidden (old shot: top bar deciding, no Decisions column). |
| `pendingOffers=research|pendingWindow=REACTION` (`52ac00cf`) | pax mixed-seed2 p1; pax random-seed1 p2 | `Divert Funding` mandatory research offer; REACTION window queue = offer player, `reaction_pause: null` | test-mode gate hides the offer -> no `OfferCard`/`ResearchOfferOverlay`; REACTION has no pause -> no reaction banner. |
| `pendingWindow=REACTION` (`05e4ad25`) | official mixed-seed2 p2; pax random-seed1 p1 | optional offer (Acropolis / Tyrant's Lament), REACTION window, `reaction_pause: null` | same gate hides the offer; `ReactionPauseBanner` returns null without pause; panel only shows the REACTION label / "Waiting for". |
| `pendingOffers=pools|pendingWindow=REACTION` (`551bb06c`) | flows predictive-in 105, flows mahact 36, pax random-seed1, pax siege-seed6 | `Predictive Intelligence: redistribute command tokens` optional; REACTION window, no pause | same gate; old pax siege shot shows "REACTION WINDOW ... WAITING FOR THE DEEPWROUGHT SCHOLARIATE" and no Decisions column. |
| `pendingOffers=generic+pools|pendingWindow=REACTION` (`6186086c`) | pax combat-seed10, pax random-seed1 (p3) | optional component offer + Predictive Intelligence; REACTION, no pause | same gate + no reaction banner. |
| `pendingOffers=deal|pendingWindow=REACTION` (`799e9703`) | flows empyrean 106, 115 (p1) | `Aetherpassage` deal offer (optional); REACTION, no pause | same gate + no reaction banner. |
| `pendingOffers=generic+research|pendingWindow=REACTION` (`efcf8ef3`) | flows jolnar 11, 12 (p1) | Focused Research + Doctor Sucaban (mandatory); REACTION, no pause | same gate + no reaction banner. |
| `pendingOffers=hyperlane` (`bd208f04`) | flows absol 48, 49 (p2) | `Hyperlane: allow other ships through yours` optional; no pending window | same gate; old shot shows only the map while the top bar names Sol deciding. |

### Changed files

- `frontend/src/domains/offers/OffersModal.tsx` — `controlsAllSeats(me)` (local play or network host
  without a seat = host test mode; seated/spectator/loading stay conservative).
- `frontend/src/domains/offers/AbilityPrompts.tsx` — `DecisionCenter` passes
  `showAll = controlsAllSeats(me)`, so host test mode shows pending offers, the research overlay and
  counts them in the yielded/minimized pill.
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` — a REACTION
  `pendingWindow` without `reactionPause` renders a `ReactionBannerShell` surface (same look):
  heading/event/responder, answer line pointing at the Decisions column, and `Pass` for an optional
  pending offer (declines it through the existing `useOfferActions`, advancing the REACTION queue);
  other seats see the neutral wait; completed windows render nothing.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` — immediate neighbour
  only: `ReactionBannerStack.live` includes an open REACTION `pendingWindow` so the banner row mounts.
- Tests: `frontend/src/domains/offers/decisionVisible.test.tsx` (new), `decisionOffersForPlayer.test.ts`,
  `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.test.tsx`.
- No change to `src/core/actor.py` wait texts, no backend changes.
- Note: a stray 0-byte duplicate
  `fuzz_reports/windows/pendingOffers-deal-pendingWindow-REACTION-799e9703__tests-factions-test_flows_empyrean.py-test_aetherpassage_po_-a5ba69da-gw3-106.db`
  at the corpus root blocked `scripts/e2e_server.py --seed-saves` (two files, same name); it was removed.
  `fuzz_reports/windows/shots/catalogue.json` was backed up and restored to the full-sweep catalogue
  (`582` saves, `2328` screenshots, `3115` windows, `1001` failed checks, generated `2026-12-18T14:44:48.863Z`).

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — **PASS** (`TypeScript: No errors found`).
- `npx eslint src/domains/offers src/domains/game-shell` — **PASS** (`ESLint: No issues found`).
- `npx vitest --run src/domains/offers src/domains/network src/domains/game-shell` — **PASS**:
  `148` files, `1000` tests passed.
- Narrowed sweep:
  `$env:AUDIT_ONLY="888e1d62,05e4ad25,52ac00cf,551bb06c,6186086c,799e9703,bd208f04,efcf8ef3"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts`
  — **PASS** (`31` saves, `124` sidecars, 0 failed `window-present`). Verdicts at 1366 / 1920 / 2560
  (all saves of each key, `run 2026-12-18T21:27:48.931Z`):
  - `pendingOffers=deal|pendingWindow=REACTION` — 2/2, 2/2, 2/2
  - `pendingOffers=generic` — 6/6, 6/6, 6/6
  - `pendingOffers=generic+pools|pendingWindow=REACTION` — 2/2, 2/2, 2/2
  - `pendingOffers=generic+research|pendingWindow=REACTION` — 4/4, 4/4, 4/4
  - `pendingOffers=hyperlane` — 3/3, 3/3, 3/3
  - `pendingOffers=pools|pendingWindow=REACTION` — 4/4, 4/4, 4/4
  - `pendingOffers=research|pendingWindow=REACTION` — 4/4, 4/4, 4/4
  - `pendingWindow=REACTION` — 6/6, 6/6, 6/6
  (`transactionTables` `c4e9b1ea` is O7 / T-0719, still red by design and not part of this ticket.)

### Anti-vacuity

- Reverted `AbilityPrompts.tsx` `showAll` to the old `me !== undefined && !me.network`:
  `decisionVisible.test.tsx` failed 4/5 — `Unable to find role="group" name "Decision: Self-Assembly
  Routines: place a mech"` (line 139), `role="dialog" name "Research: Divert Funding"` (line 182),
  `/Decisions/` pill at line 198, `"Minimize decisions to see the board"` at line 218. Restored:
  5/5, combined targeted run `58 passed`.
- Reverted the REACTION branch in `ReactionPauseBanner.tsx` to `if (!pause) return null;`:
  `ReactionPauseBanner.test.tsx` failed 3/16 — `Unable to find role="status" name "Reaction window"`
  at lines 249, 261, 270. Restored: 16/16, combined targeted run `58 passed`.

### Skipped checks

- Backend full QA (`pytest`, `ruff`, `mypy` on `src`) — no backend code touched.
- Full e2e window sweep (582 saves) — T-0721 run 3; only the narrowed sweep above ran.
- `frontend/src/entities/lookup/relics.test.ts:66` — LORE-1 freeze, expected failure.

### Open questions

- The run-2 screenshots were taken in host test mode (`/network/me` `{network:true, host:true,
  player_id:null}`, header "Test mode · controlling"), while the current local-mode e2e server returns
  `network:false`. The new fix covers both; `decisionVisible.test.tsx` pins the host-test-mode branch.

### Attempt 2

- `frontend/src/domains/game-shell/components/GameStatePanel.tsx`: `WindowSection` now uses
  `controlsAllSeats(me)` (the shared selector from `OffersModal.tsx`) for `hasOwnOffer`, so host test
  mode shows the offers line instead of "Waiting for X.";
  `frontend/src/domains/game-shell/components/GameStatePanel.test.tsx` covers host test mode and a
  seated host (plus the existing spectator/loading cases).
- NIT applied: `SeatControl` carries `spectator?: boolean`; `controlsAllSeats` returns `false` for a
  spectator; covered in `decisionOffersForPlayer.test.ts`.
- Anti-vacuity: reverting the `GameStatePanel.tsx` gate to `me !== undefined && !me.network` failed
  `GameStatePanel.test.tsx:119` ("host test mode (seatless host) controls every seat..." — status had
  "Waiting for" instead of "Decide on the pending offers"). Restored: 8/8 in that file.
- QA: `npx tsc --noEmit -p tsconfig.app.json` — PASS; `npx eslint src/domains/offers
  src/domains/game-shell` — PASS; `npx vitest --run src/domains/offers src/domains/network
  src/domains/game-shell` — PASS (148 files, 1001 tests). Playwright not run (designer e2e running;
  previous narrowed sweep stands).

## Out of scope

- Backend (`src/core`, `src/engine`); the bot deadlock is T-0715.
- Visual redesign of the Decisions column (designer).
- `frontend/src/entities/lore/**`.
