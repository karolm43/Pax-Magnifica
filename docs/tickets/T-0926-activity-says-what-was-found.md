---
id: T-0926
title: Activity on the game screen says what was found, and the card of a map token no longer flickers
status: review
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

**Addition (user, 2026-12-25):** when two planets are explored in one commit (two `explore_card` / `card_revealed` pairs — crf1 on Corneeq, crf7 on Resculon — and two `relic_fragment` facts), the notice at the top names only one card. `Notifications/notices*`: the notice names every planet with its card, in one notice (all effects of one play are one notice), readable also with three planets, each card with its own hover text. Do not touch the exploration window or `src/core/exploration.py` (T-0929: the explorer sees every card in the window again and gets no notice about their own cards; the notice stays for the other players and bots).

## Steps

1. One list says for every fact type of `frontend/src/entities/data/activity.gen.ts` whether the short Activity shows it: `news` or `full log only`. Exhaustive by type, so that a new fact type does not compile without a decision. `notices.ts` and `Log.tsx` read the same list (`+frontend/src/domains/game-shell/components/ActivityPanel/activityNews.ts`); the notice keeps its own rules on top of it
   (not your own moves, a relic has its scene).
   - News: a revealed or explored card and what became of it (kept, attached, discarded), relic and fragment, action card, leader, breakthrough, used ability, technology, scored objective, law, points, custodians, planet lost or destroyed, unit destroyed outside a battle, a card taken or a queued play.
   - Full log only: payments, trade goods, commodities, command tokens, exhausted and readied cards, passes, reshuffles, set-up placement.
   - The whole table goes into `## Result`; the user reads it there and may move a line.
2. `Log.tsx`: under the headline the news facts of the entry that the headline does not name already, in the sentences of `describeActivity`, with their hover. One entry stays one block. Plain style; the look belongs to T-0909.
3. The exploration line names planet and card, also when several planets are explored in one commit.
4. `Token.tsx` / `overlays.tsx`: the cause of the wrong place is fixed where it is, for all popovers. A card that only informs also never takes the pointer from its token (it has nothing to click), so that a near miss cannot start the loop again.
5. `src/core/offers.py`: the use of a copied agent through an offer writes the same note as every other use, in one central place. A requested deal (54.15) must not say Ssruu.
6. `useActivityContext.ts`, `ActivityPanel.tsx`, `Log.tsx`: an old entry is not described again when a new one arrives.
7. Tests: the entry of an invasion with an explored fragment, an attachment and two planets; the guard over all fact types (`+frontend/src/domains/game-shell/components/ActivityPanel/activityNews.test.ts`, `+frontend/src/domains/game-shell/components/ActivityPanel/useActivityContext.test.tsx`); a pointer that stays on the token while its card is open; Suffi An through an offer in `tests/factions/test_yssaril.py`; describing is not repeated for old entries; one commitment exploring two and three planets in one notice.

## Done when

- After an invasion Activity beside the map says who explored what and which card it was, for every player at the table, with the card text on hover.
- Everything the notice tells about others can be read in Activity beside the map.
- At 2560x1440 the pointer rests on the upper, middle and lower part of an Ingress token for 3 s: the lines start once and stay, the card opens once and does not cover the token.
- A client gets no fact it did not get before.
- The user reads the table of step 1, the cause of point 2, the risk cases (`docs/tickets/README.md` `### Wider checks`), the addition (two and three planets in one notice) and `### Anti-vacuity` in `## Result`.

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

## Result

Status: review. A backend restart picks up the new offer notes and `explore_card` planet/position facts; a frontend reload picks up the list, the short Activity lines and the popover position fix.

### Changed files

- `src/core/activity.py` — `explore_card` facts now carry the explored `planet` and `position`, for both the open exploration draw and each self-resolved outcome.
- `src/core/offers.py` — one central `_note_use` after `accept`: an accepted component offer writes the same `ability_used` note as any other use when its hook wrote none (own richer notes win); on a 54.15 deal the note belongs to the owner, so Ssruu is never named.
- `tests/test_activity.py` — new invasion entry test with a kept fragment, an attachment and two explored planets (also strict projection equality for another player); existing `explore_card` test asserts planet/position.
- `tests/factions/test_yssaril.py` — Suffi An copied through an offer notes its use; requested Suffi An deal never says Ssruu.
- `frontend/src/domains/game-shell/components/ActivityPanel/activityNews.ts` (new) — the one exhaustive list `FACT_NEWS` over the generated `ActivityFactType` union.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — described facts carry their type, `named` lists the keys the headline already says, `explore.resolve` headline names its planet, `explore_card` line names its planet/system.
- `frontend/src/domains/game-shell/components/ActivityPanel/useActivityContext.ts` — keeps the same context object while what it reads (players, tile positions, faction names, strategy card map) is unchanged.
- `frontend/src/domains/game-shell/components/GameScreen/Log.tsx` — memoized `LogLine`; one entry block with headline and the news facts not named by it.
- `frontend/src/domains/game-shell/components/Notifications/notices.ts` — reads `FACT_NEWS` first; its own rules on top stay.
- `frontend/src/ds/overlays.tsx` — `Popover.Positioner` and `Tooltip.Positioner` are `position: absolute` from the first render; `Popover` gains `passThrough` (pointer-through card).
- `frontend/src/domains/map/components/Token.tsx` — the token rule card uses `passThrough`.
- `frontend/e2e/popover-scale.e2e.ts` — new 2560x1440 (scale 1.083) Ingress token test: upper/middle/lower rest for 3 s, one enter/no leave, card above token, pointer stays on token.
- Tests: `ActivityLine.test.tsx`, `Log.test.tsx`, `notices.test.ts`, `Token.test.tsx`, `SmoothPopover.test.tsx`; new `activityNews.test.ts`, `useActivityContext.test.tsx`.
- `ActivityPanel.tsx` itself needed no edit: `Row` was already `memo`; the re-description came from the fresh context object, now fixed in `useActivityContext.ts`.

### Step 1 — one list for every fact type

The live copy is `frontend/src/domains/game-shell/components/ActivityPanel/activityNews.ts` (`FACT_NEWS: Record<ActivityFactType, "news" | "full">`); `notices.ts` gates its card rules with it, `Log.tsx` filters the short lines with it. Notes on choices outside the ticket's explicit list: `units` is news so unit losses outside battle (Space Cannon, Bombardment, effects) show; production gains are named by the headline and hidden, while battle-loss entries also carry `units` (they share the type, so their lines stay in the short log); `relic_fragment`/`attached`/`frontier_card`/`ocean_card`/`plot_*` follow "card and what became of it"; `promise`/`promissory_in_play` are news, `promissory_traded`/`debt` are trade/payment (full log); all faction movement/board-token/FX facts stay in the full log; `custodians_*`, planet gain/loss/destruction, `winner`/`eliminated` are news.

| Fact type | Short Activity |
|---|---|
| `ability_used` | news |
| `action_card` | news |
| `action_card_discarded` | news |
| `action_card_revealed` | news |
| `action_card_taken` | news |
| `agenda` | news |
| `agenda_placement` | full log only |
| `area` | full log only |
| `attached` | news |
| `battle_result` | full log only |
| `battle_retreat` | full log only |
| `breach_flipped` | full log only |
| `breach_placed` | full log only |
| `breach_removed` | full log only |
| `breakthrough_unlocked` | news |
| `cannon_shot` | full log only |
| `card_reveal_source` | full log only |
| `card_revealed` | news |
| `carried` | full log only |
| `cc` | full log only |
| `coexisting` | full log only |
| `commodities` | full log only |
| `commodities_as_tg` | news |
| `crimson_swap` | full log only |
| `custodians_placed` | news |
| `custodians_removed` | news |
| `custodians_returned` | news |
| `debt` | full log only |
| `deck_reshuffled` | full log only |
| `destruction_prevented` | news |
| `eanautic_dive` | full log only |
| `effect` | news |
| `eliminated` | news |
| `executive_agenda` | news |
| `explore_card` | news |
| `faction_flipped` | news |
| `faction_token` | full log only |
| `faction_token_removed` | full log only |
| `fracture_entered` | news |
| `frontier_card` | news |
| `frontier_tokens` | full log only |
| `galvanized` | full log only |
| `gravity_drive` | full log only |
| `hand` | full log only |
| `hero_planet` | full log only |
| `hero_ship` | full log only |
| `icon_rally` | full log only |
| `landed` | full log only |
| `last_dispatch` | news |
| `law_enacted` | news |
| `law_repealed` | news |
| `laws_blanked` | news |
| `leader` | news |
| `leader_tg` | full log only |
| `legendary_ability` | news |
| `move_route` | full log only |
| `moved` | full log only |
| `objective_revealed` | news |
| `objective_scored` | news |
| `obsidian_fx` | full log only |
| `ocean_card` | news |
| `offer_lapsed` | full log only |
| `overrule_performed` | news |
| `phase_started` | full log only |
| `planet_destroyed` | news |
| `planet_exhausted` | full log only |
| `planet_gained` | news |
| `planet_lost` | news |
| `plot_placed` | news |
| `plot_revealed` | news |
| `plot_secret` | news |
| `plot_token` | full log only |
| `promise` | news |
| `promissory_in_play` | news |
| `promissory_traded` | full log only |
| `queued_played` | news |
| `reactions_passed` | full log only |
| `relic` | news |
| `relic_fragment` | news |
| `repaired` | full log only |
| `rider` | news |
| `rider_settled` | news |
| `rift_lost` | news |
| `role_declared` | news |
| `secondary_skipped` | full log only |
| `secret_scored` | news |
| `setup_placement` | full log only |
| `skimmed` | news |
| `speaker` | full log only |
| `strategy_card_exhausted` | full log only |
| `strategy_card_gained` | news |
| `strategy_card_readied` | full log only |
| `strategy_card_returned` | news |
| `structures_landed` | full log only |
| `sundered` | news |
| `supernova` | news |
| `survival_instinct` | full log only |
| `system_token` | full log only |
| `tactical_finished` | full log only |
| `tarrock_result` | news |
| `tech` | news |
| `tech_exhausted` | full log only |
| `tech_lost` | news |
| `tech_readied` | full log only |
| `tg` | full log only |
| `tile_replaced` | news |
| `unit_wormhole` | full log only |
| `unit_wormhole_removed` | full log only |
| `units` | news |
| `votes_moved` | news |
| `vp` | news |
| `winner` | news |

### Cause of the wrong place (point 2) and fix

Measured in this worktree on a copy of the user's `game-20261225-114006.db` with my own servers (`:8130` backend, `:5303` frontend; both stopped afterwards), viewport 2560x1440 → root CSS zoom `1.08333`:

- **Before:** Ingress token client box x 1386.69, y 665.17, 32.62×32.96. Hover card opened with Positioner `position: absolute; transform: translate(1243px, 380px)` at client box x 1346.58, y 411.67, 346.66×299.94 — bottom 711.67 > token top 665.17, so the card covered the token; `elementFromPoint` at the token centre was the card's lore paragraph; the token got `mouseleave` (related target the lore), the card closed, the pointer re-entered the token and the cycle repeated about every 0.7 s (observed mouseout at t=757 ms, re-enter t=1095 ms, leave t=1823 ms; transforms stayed the same).
- **Cause:** Base UI starts `Positioner` as `position: fixed` (`useAnchorPositioning`: `resolvedPosition = isPositioned ? positionMethod : "fixed"`) and changes to `absolute` only after its first measurement. Floating UI's first `computePosition` therefore sees `window` as the offset parent and skips dividing the anchor's client rect by the zoomed portal root's scale; it writes those client coordinates into `transform: translate(...)` inside the zoomed root, where the browser multiplies them by the zoom again. The error is anchor position × (zoom − 1) (+117 px x, +55 px y here); at 0.85 it goes the other way (card too far above the token), so it was never a Token fault; every popover/Tooltip through `overlays.tsx` shared it.
- **Fix:** `overlays.tsx` gives `Popover.Positioner` and `Tooltip.Positioner` `position: absolute` from the first render, so the first measurement uses the zoomed portal root (`#ds-portal-root`) as offset parent and Floating UI divides by its scale. Verified on the same token: Positioner `position: absolute; transform: translate(1135px, 329px)`, client box x 1229.58, y 356.42, 346.66×299.94; card bottom 656.36, gap above token 8.81 px, centre dx −0.08 px; resting on upper, middle and lower parts gave 1 `mouseenter`, 0 `mouseleave`, card stayed open; `elementFromPoint` at the token centre was still the token sprite (card `pointer-events: none` via `passThrough`). A near miss on the card can no longer restart the loop because the card never takes the pointer from its token.
- Note: `frontend/src/ds/forms.tsx` `Select.Positioner` uses the same Base UI initial-`fixed` pattern but is outside this ticket's files and not a popover; it may show the same shift at zoom > 1 and was not touched.

### Addition — every planet with its card in one notice

The two-planet test was red before the change: an `explore.resolve` commit's headline only said "Hacan resolved Cultural Relic Fragment" (no planet), the headline marked the subject card `crf7` as already said, and the only other sentence named Corneeq, so Resculon was missing. Now `explore.resolve` takes its planet from the `card_revealed` fact of its subject card, and the other `card_revealed` facts each add their own planet/card sentence. `notices.test.ts` covers the two-planet facts (`crf1` Corneeq + `crf7` Resculon + two `relic_fragment` facts) and a three-planet case (`crf1`/`aw1`/`ds`) that renders one notice with all planets/cards and hovers a card's own `Named` tooltip. Exploration window / `src/core/exploration.py` untouched (T-0929).

### QA

- `uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_visibility.py tests/factions/test_yssaril.py tests/factions/test_flows_yssaril.py` → 313 passed in 18.66s.
- `uv run ruff check src tests` → All checks passed.
- `uv run mypy src tests` → Success: no issues found in 929 source files.
- `uv run pytest -q tests/test_tickets.py` → 6 passed.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → clean.
- `npx eslint src/domains/game-shell src/domains/map/components src/ds src/shared/ui e2e/popover-scale.e2e.ts` → clean.
- `npx vitest --run src/domains/game-shell src/domains/map src/ds src/shared/ui` → 214 test files, 1704 tests passed.
- `npm run build` → built OK (10m 27s under the running machine load; only the existing chunk-size warning).
- Old tests of the changed flows, found by searching `offers.accept` / `ability_used` across `tests/`: 1119 passed (cooperative, offers, invasion, reaction pause, relics, technologies, pax, bastion, firmament, l1z1x, nekro, ralnel, saar, rulings).
- **Skipped:** `npm run e2e -- popover-scale.e2e.ts` — per the brief another e2e run is using the machine; orchestrator runs it after reviews. The spec is updated. Own browser measurement used `:5303`/`:8130` on a copy of the save; both stopped.

### Risk cases (Wider checks)

- **Neighbouring exploration mechanics** — every exploration path now puts planet/position on `explore_card`: `tests/test_activity.py::test_invasion_entry_names_both_explored_planets_cards_and_attachments`, `::test_revealed_exploration_card_is_listed`, plus existing T-0487/T-0906 tests (all in the 313 green).
- **The moment — two uses/offers in a row, deals** — `tests/factions/test_yssaril.py::test_ssruu_suffi_an_through_an_offer_notes_the_use`, `::test_requested_suffi_an_deal_never_says_ssruu`, existing `::test_ssruu_kopiuje_suffi_an`; `tests/test_activity.py::test_requested_deal_on_the_owners_agent_never_says_ssruu` and `::test_borrowed_agent_note_names_the_leader_really_used` (all green).
- **Own richer notes not doubled; old offer flows** — 1119 old tests over `offers.accept` and `ability_used` passed; hooks that write `covers` notes (Mendosa, Pillage, Dacxive, …) keep one note.
- **Save and load** — no schema change; `explore_card` planet/position are optional on old saves (`test_stored_entry_without_via_loads`, old `explore_card` entries without planet render through `revealPlace` null); `activityNews` is frontend-only.
- **Bots** — no bot decision logic touched (`src/engine/` untouched); notifications for bots are the same feed facts.
- **What other players see / privacy** — same public facts as before plus planet/position on an already public reveal fact; strict projection equality in the new invasion test; no new projection field.
- **Notice one/two/three planets** — `notices.test.ts` two-planet and three-planet tests; existing quiet/filter tests still pass; explorer-window change explicitly left to T-0929 (not tested here).
- **Activity beside map and old entries** — `Log.test.tsx` invasion entry (planets/card/hover), `::hides facts the headline already says`, `::does not describe old entries again`; `useActivityContext.test.tsx` stable context on refetch; existing `ActivityPanel.test.tsx` row memo tests pass.
- **Token / all popovers** — `Token.test.tsx::the rule card never takes the pointer from its token`; `SmoothPopover.test.tsx::positions absolute from the first frame and can pass the pointer through`; new `popover-scale.e2e.ts` 2560x1440 Ingress test and existing 0.85/1/1.25 checks (e2e not run here, orchestrator).
- **`ds/forms.tsx` Select** (same Base UI initial-fixed pattern, out of ticket files) — no test; noted above as a possible remaining zoom issue for Select only.

### Anti-vacuity

Each new behaviour was temporarily reverted by editing the production file, the named test run failed on the stated line, then the edit was restored and the same test run was green:

- `tests/test_activity.py::test_invasion_entry_names_both_explored_planets_cards_and_attachments` — removing `planet`/`position` from `explore_card` in `src/core/activity.py` → failed at `tests/test_activity.py:939` (`('explore_card', 'crf1', None, None, 'cultural') != ('explore_card', 'crf1', 'lodor', '101', 'cultural')`); restored → green.
- `tests/test_activity.py::test_revealed_exploration_card_is_listed` — same revert → failed at `tests/test_activity.py:970` (`(None, None) != ('jord', '101')`); restored → green.
- `tests/factions/test_yssaril.py::test_ssruu_suffi_an_through_an_offer_notes_the_use` — commenting out `_note_use` in `src/core/offers.py` → failed at `tests/factions/test_yssaril.py:488` (`ability_used ... 'leaders:mentakagent'` missing); restored → green.
- `tests/factions/test_yssaril.py::test_requested_suffi_an_deal_never_says_ssruu` — same revert → failed at `tests/factions/test_yssaril.py:510` (`ability_used` list empty); restored → green.
- `notices.test.ts > one commit that explores two planets names both planets and their cards in one notice` — removing the planet from `explore.resolve` headline in `describeActivity.tsx` → failed at `notices.test.ts:155` (`expected ... to contain "Resculon"`, received `Hacan resolved Cultural Relic Fragment...`); restored → green.
- `notices.test.ts > three planets explored in one commit stay one readable notice, every card with its hover` — same revert → failed at `notices.test.ts:179` (`expected ... to contain "Lodor"`); restored → green.
- `Log.test.tsx > an invasion entry says every explored planet with its card, kept fragment and attachment` — dropping the news-fact lines in `Log.tsx` → failed at `Log.test.tsx:120` (`expected ... to contain "Corneeq"`); restored → green; removing `revealPlace` from the `explore_card` line in `describeActivity.tsx` → failed at `Log.test.tsx:124` (`expected ... to contain "revealed Cultural Relic Fragment on Corneeq (Cultural)"`); restored → green.
- `Log.test.tsx > hides facts the headline already says` — emptying `namedIndexes` in `describeActivity.tsx` (`headlineNamesFact` off) → failed at `Log.test.tsx:160` (`expected 2 to be 1` for `/infantry/gi`); restored → green.
- `Log.test.tsx > does not describe old entries again when a new entry arrives` — unwrapping `LogLine` from `memo` in `Log.tsx` → failed at `Log.test.tsx:141` (`expected true to be false`, old activity described again); restored → green.
- `useActivityContext.test.tsx > returns the same object when tile positions, players and game data are equal` — disabling the content-key early return in `useActivityContext.ts` → failed at `useActivityContext.test.tsx:40` (`expected {...} to be {...}`); restored → green. (`ActivityPanel.tsx` `Row` memo was already present; this is the production change that makes it hold across feed refetches.)
- `Token.test.tsx > the rule card never takes the pointer from its token` — removing `passThrough` from `Token.tsx` → failed at `Token.test.tsx:169` (`expected '' to be 'none'` on popup pointerEvents); restored → green.
- `SmoothPopover.test.tsx > positions absolute from the first frame and can pass the pointer through` — removing `position: "absolute"` from `Popover.Positioner` style in `overlays.tsx` → failed at `SmoothPopover.test.tsx:94` (`expected 'fixed' to be 'absolute'`); restored → green. The browser measurement above is the same red/green for the layout itself (the e2e spec was not run here).
- `activityNews.test.ts` guard — temporarily removing one key (`vp`) from `FACT_NEWS` → failed at `activityNews.test.ts:8` (key lists differ) and `:36` (`vp: expected false to be true`); restored → green.
- `notices.ts` reading `FACT_NEWS` has no current fact type that would change a notice if the guard were removed (every card rule it keeps is a news type); the exhaustive type record plus the `activityNews.test.ts` guard cover the list itself.

### Attempt 2

Status: review. Supersedes the note mechanics and the short-Activity details of the first result above.

#### Notes on accepted offers (points 1–3)

The note decision now lives in one shared rule, `triggers.note_visible_use`, used by `_run_visible`, `triggers.accept_offer` (around the hook call), and `cooperative._accept_component` (around the owner's component play). `offers._note_use` is gone; `offers.accept` relies on those two central callers. `triggers.offer_component` gives the component key for a lapse/lapse-free offer: a deal's `source` (`cooperative.py`), else `rules_hooks.hook_component_key(hook)` (so a decision hook whose own note names the decider is covered too).

- State-change snapshot is only around the hook/component call: a lapsed mandatory offer returns before the hook and leaves only its `lapsed` fact; a `"Do not use"` answer leaves the hook state unchanged and writes no note.
- Own-note check looks for any note of that component written during the call, whoever it names (the hook may write under the decider, as Deepgloom Scheming and Keleres tolls do); then no generic note is added.
- A component deal (`hook_seq == -1`, `hook_id is None`) takes the component from the deal's `source`; the note names the deal's owner.
- `tests/test_offers.py`: `test_a_lapsed_mandatory_offer_gets_no_use_note`, `test_assault_cannon_offer_leaves_exactly_one_use_note`; `tests/factions/test_yssaril.py`: tightened exact note counts in `test_ssruu_suffi_an_through_an_offer_notes_the_use` and `test_requested_suffi_an_deal_never_says_ssruu`, new `test_deepgloom_scheming_use_leaves_one_note_for_the_decider` and `test_deepgloom_scheming_do_not_use_leaves_no_note`; `tests/test_cooperative.py`: `test_yssaril_buying_a_component_agent_exhausts_the_owners` asserts exactly one `ability_used` note for the component deal.

#### Short Activity lines (point 4) and other review items (5–8)

- `describeActivity.tsx`: `shortFacts` builds `Described.short`: one line per explored planet, combining `explore_card`/`card_revealed` with `relic_fragment`/`attached`/`frontier_card` for that planet/card, so a card is named once and its fate is on the same line; `facts` still carries every fact for the full log. `Log.tsx` renders `view.short ?? view.facts` as one line per explored planet (two planets = two lines; listed as direct children of the entry block).
- `headlineFor` now returns `{ node, namedIndexes }` via the marking pass in `headlineNode`; `headlineNamesFact` is deleted. `useActivityContext` returns the cached context on identical `players`/`tilePositions`/`gameData` references before building maps or `JSON.stringify`, and refreshes those references on a content-key hit.
- `forms.tsx` gives `BaseSelect.Positioner` `position: "absolute"` from the first render.
- `notices.ts` drops the `isNewsFact` gate in `factCard`; its comment states the switch's types are a subset of `activityNews` news facts, pinned by `notices.test.ts` ("its own fact list is a subset of the news facts"); `activityNews.test.ts` no longer repeats the definition.
- `Log.test.tsx` counts the two/one news lines and asserts each card is named once; new attached-same-card line test. `useActivityContext.test.tsx` asserts the same-reference path does not call `JSON.stringify`.

#### QA (attempt 2)

- `uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_visibility.py tests/factions/test_yssaril.py tests/factions/test_flows_yssaril.py` → **315 passed** in 63.30s.
- `uv run pytest -q tests/test_offers.py tests/test_cooperative.py tests/test_cooperative_turn_end.py tests/test_cooperative_specs.py tests/test_triggers.py` → **160 passed** in 44.70s.
- `uv run ruff check src tests` → All checks passed.
- `uv run mypy src tests` → Success: no issues found.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → clean.
- `npx eslint src/domains/game-shell src/domains/map/components src/ds src/shared/ui` → clean.
- `npx vitest --run src/domains/game-shell src/domains/map src/ds src/shared/ui` → **1707 passed**.
- `npm run build` → built OK in 7m 25s (only the existing chunk-size and unresolved runtime-asset warnings).
- `uv run pytest -q tests/test_tickets.py` → 6 passed.
- Final combined run of ticket QA + offers/cooperative/triggers/tickets tests (after the last edits) → **481 passed** in 63.26s.
- **Skipped:** `npm run e2e -- popover-scale.e2e.ts` — no Playwright in this rework per brief; spec unchanged from round 1; orchestrator runs it after reviews.

#### Anti-vacuity (points 1–4)

Each production piece was temporarily changed by editing our own working file, the named new test failed, then the edit was restored and the test run was green:

- **1a lapsed mandatory offer:** added `ability_notes.note(work, offer.player_id, offer_component(offer))` after the lapse note in `triggers.accept_offer` → `tests/test_offers.py::test_a_lapsed_mandatory_offer_gets_no_use_note` failed at `tests/test_offers.py:209` (`[('offer_lapsed', 'agendas:test_lapse'), ('ability_used', 'agendas:test_lapse')] != [('offer_lapsed', 'agendas:test_lapse')]`); restored → green.
- **1b "Do not use":** removed `state.model_dump_json() == before` from `note_visible_use` → `tests/factions/test_yssaril.py::test_deepgloom_scheming_do_not_use_leaves_no_note` failed at `tests/factions/test_yssaril.py:814` (`after.ability_notes` gained `{'seq': '2', 'player': 'p1', 'component': 'breakthroughs:yssarilbt', 'detail': ''}`); restored → green.
- **2 own note under the decider:** added `entry.get("player") == pid` back to the own-note check → `tests/factions/test_yssaril.py::test_deepgloom_scheming_use_leaves_one_note_for_the_decider` failed at `tests/factions/test_yssaril.py:799` (`assert 2 == 1`: p2's own hook note plus a generic p1 note); restored → green.
- **3 component deal:** commented out `triggers.note_visible_use` in `cooperative._accept_component`'s `faction_components.play` branch → `tests/test_cooperative.py::test_yssaril_buying_a_component_agent_exhausts_the_owners` failed both cases at `tests/test_cooperative.py:450` (`assert [] == [('p1', 'leaders:hacanagent')]`); restored → green.
- **3 accepted-offer/combat-start path:** commented out `note_visible_use` in `triggers.accept_offer` → `tests/test_offers.py::test_assault_cannon_offer_leaves_exactly_one_use_note` failed at `tests/test_offers.py:182` (`assert [] == [('p1', 'technologies:asc')]`); restored → green.
- **4 one line per explored planet:** changed `Log.tsx` to filter `view.facts` instead of `view.short ?? view.facts` → `Log.test.tsx` failed at `src/domains/game-shell/components/GameScreen/Log.test.tsx:125` (`expected [ …(6) ] to have length 2 but got 6`) and `:149` (`expected [ …(3) ] to have length 1 but got 3`); restored → green.

#### Files changed in attempt 2

`src/core/triggers.py`, `src/core/offers.py`, `src/core/cooperative.py`, `tests/test_offers.py`, `tests/factions/test_yssaril.py`, `tests/test_cooperative.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `ActivityPanel/useActivityContext.ts`, `ActivityPanel/useActivityContext.test.tsx`, `ActivityPanel/activityNews.test.ts`, `GameScreen/Log.tsx`, `GameScreen/Log.test.tsx`, `Notifications/notices.ts`, `Notifications/notices.test.ts`, `src/ds/forms.tsx`; ticket.


### Attempt 3

Status: review. Rework of points 1-5 from the round-2 review; supersedes the note-label fallback and short-Activity grouping details of `### Attempt 2`.

#### Point 1 - offer notes only for component keys

`triggers.offer_component` now returns `str | None`: a deal's `source`, else `rules_hooks.hook_component_key(hook)`, else `None`; it never falls back to `offer.label`. Only the three `ability_notes.lapsed` call sites (`drop_unanswerable_offers`, `_drop_stale_offers`, `accept_offer`) use `offer_component(offer) or offer.label`. `accept_offer` passes the possibly-`None` key to the one shared `note_visible_use`, which writes nothing for `None`. Edict's follow-up (own `abilities:edict` note, `mahact.py:220`), Deepwrought starting research (own `abilities:researchteam` note) and Arborec Stymie token-pool follow-up (no own note) no longer inherit a label sentence (`"Edict: give 1 command token..."`, `"Deepwrought: starting research"`, `"Stymie: token from your command sheet"`).

#### Point 2 - `note_visible_use` callers and return paths

`note_visible_use` is still the ONE rule (own-note check any player, non-lapsed, state-change guard). Table of every caller and every return path of the wrapped call:

| Caller / wrapped call | Return path | Who writes the note | `ability_used` count |
|---|---|---|---|
| `triggers._run_visible` / `hook.fn(state, pid, context)` | `hook.covers is None` (early return; `note_visible_use` not called) | hook only if it notes | 0 generic |
| same | returns normally, state unchanged | nobody | 0 |
| same | returns normally, state changed, hook wrote an own note for `hook.covers` (any player) | hook | 0 generic; own note as written |
| same | returns normally, state changed, no matching own note | `note_visible_use` (generic) | 1 (pid, covers) |
| same | raises | nobody | 0 (no commit) |
| `triggers.accept_offer` / `hook.fn(work, owner, context)` | mandatory-lapse early return before the hook | `ability_notes.lapsed` | 0 `ability_used` (1 `offer_lapsed`) |
| same | hook returns, state unchanged ("Do not use") | nobody | 0 |
| same | hook returns changed, own note matches `offer_component(offer)` | hook | 0 generic; own note as written |
| same | hook returns changed, no own note, key from deal/hook present | `note_visible_use` (generic) | 1 (owner, key) |
| same | hook returns changed, `offer_component` is `None` (faction follow-up with no key) | hook only | 0 generic (own note if any, else 0) |
| same | raises | nobody | 0 |
| `cooperative._accept_component` tech branch / `component_action.play_component_action` | returns changed, own note for the source | component effect | 0 generic; own as written |
| same | returns changed, no own note | `note_visible_use` (generic) | 1 (owner, source) |
| same | returns unchanged | nobody | 0 |
| same | raises | nobody | 0 |
| `cooperative._accept_component` non-tech branch / `faction_components.play` | queue branch returns `(new_state, implemented)` with a new queued entry | nobody at accept (`queue_outcome` skips `note_visible_use`) | 0 at accept |
| same, queued resolution | `queued_plays.resolve_next` -> `_note_resolved`, then `faction_components.play` resolves | `_note_resolved` (`queued_played`) + hook's own note | 0 generic; 1 `queued_played` + hook's own `ability_used` (e.g. Thundarian 1) |
| same, taken back | `queued_plays.take_back` | nobody | 0 |
| same, returned unused | `resolve_next` legality fail -> `_return_entry` | nobody | 0 (no note) |
| same, immediate window use | `faction_components.play` -> `_use_in_window` changed, own note | hook | 0 generic; own as written |
| same | `_use_in_window` changed, no own note | `note_visible_use` (generic) | 1 (owner, source) |
| same | `_use_in_window` unchanged | nobody | 0 |
| same, action component | `play_component_action` changed, own/generic, unchanged, or raises | hook / `note_visible_use` / nobody | 0 or 1 as the tech branch |
| any caller | `note_visible_use` itself: component falsy or `state.model_dump_json() == before`, or own note for the component already in `ability_notes` | nobody | 0 |

`cooperative._accept_component` now checks `queued_plays.queue_outcome` before calling `note_visible_use`; a queued deal leaves no use note at acceptance (so a taken-back play is clean), the resolution adds the hook's own note plus `queued_played`, and an immediate play still gets one generic note when the effect wrote none.

#### Point 3 - tests

- Guard: `tests/test_offers.py::test_offer_and_deal_components_are_component_keys` checks every `decide=True` hook (`offer_component` and pull `hook.covers`) and every cooperative pull component deal source is `category:id` from `ComponentCategory`, never the label sentence.
- Exact counts: `tests/factions/test_mahact.py::test_edict_follow_up_leaves_one_use_note` (entry: 1 `ability_used` `abilities:edict`; 2 notes total after two Edict steps); `tests/factions/test_deepwrought.py::test_starting_research_follow_up_leaves_one_note_per_research` (entry: 1 `ability_used` `abilities:researchteam`; 2 notes total for two researches); `tests/factions/test_arborec.py::test_stymie_follow_up_leaves_no_use_note` (0 `ability_used`; entry facts `cc` + `system_token`); `tests/test_queued_plays.py::test_component_deal_queued_resolved_and_taken_back_notes` (queued: 0 `ability_used`; resolved: 1 `ability_used` `leaders:nomadagentthundarian` + 1 `queued_played` `leader:nomadagentthundarian`; taken back: 0 notes). The deal uses Nomad's Thundarian (owner p3 watching, requester p1) in a combat roll pause, so `faction_components.play` queues it.

#### Points 4-5 - short Activity

- `describeActivity.tsx`: `shortFacts` groups exploration facts by card first, place second (`card:<id>` else `place:<planet>`), so an old entry with `explore_card` (no planet) + `card_revealed` (with planet) is one line; `explorationLine` merges the group's planet/position into an old `explore_card` sentence and emits only what an `explore.resolve` headline does not name (named bases omitted, leaving the fate e.g. `kept fragment`).
- `Described.short` is required; `Log.tsx` renders `view.short` (memoized `LogLine`) with no `view.short ?? view.facts` fallback.
- Tests: `Log.test.tsx` counts lines for the old-entry pair (1 line), the `explore.resolve` named-headline case (short line exactly `kept fragment`, planet once), plus the existing two-planet/one-line/attached tests; `ActivityLine.test.tsx` adds the required `named`/`short`.

#### QA (attempt 3)

- `uv run pytest -q -n 4 tests/test_activity.py tests/test_activity_contract.py tests/test_visibility.py tests/factions/test_yssaril.py tests/factions/test_flows_yssaril.py tests/test_offers.py tests/test_cooperative.py tests/test_queued_plays.py tests/factions/test_mahact.py tests/factions/test_flows_mahact.py tests/factions/test_deepwrought.py tests/factions/test_flows_deepwrought.py tests/factions/test_arborec.py tests/factions/test_flows_arborec.py tests/test_tickets.py` -> **568 passed** in 22.96s.
- `uv run ruff check src tests` -> No issues found.
- `uv run mypy src tests` -> No issues found.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> No errors found.
- `npx eslint src/domains/game-shell src/domains/map/components src/ds src/shared/ui` -> No issues found.
- `npx vitest --run src/domains/game-shell src/domains/map src/ds src/shared/ui --maxWorkers=3` -> **1709 passed**.
- Focused new backend tests: **5 passed**.
- **Skipped:** `npm run build` and `npm run e2e -- popover-scale.e2e.ts` per the round-2 brief (no build, no Playwright; orchestrator runs them after review). Earlier round-1 status for those stays in `### QA`.

#### Anti-vacuity (points 1, 2, 4)

- **Point 1 (label fallback):** temporarily restored `or offer.label` in `triggers.offer_component` -> `test_offer_and_deal_components_are_component_keys` failed at `tests/test_offers.py:221` (`AssertionError: Speaker: who cast the most votes`); `test_edict_follow_up_leaves_one_use_note` failed at `tests/factions/test_mahact.py:293` (`assert 2 == 1`); `test_starting_research_follow_up_leaves_one_note_per_research` failed at `tests/factions/test_deepwrought.py:179` (`['abilities:researchteam', 'Deepwrought: starting research'] == ['abilities:researchteam']`); `test_stymie_follow_up_leaves_no_use_note` failed at `tests/factions/test_arborec.py:371` (`['Stymie: token from your command sheet'] == []`). Restored -> 4 passed in 1.86s.
- **Point 2 (queued component deal):** temporarily changed `if not queued:` to `if True:` in `cooperative._accept_component` -> `test_component_deal_queued_resolved_and_taken_back_notes` failed at `tests/test_queued_plays.py:284` (`['leaders:nomadagentthundarian'] == []` on the accept entry's `ability_used`). Restored -> 1 passed in 1.17s.
- **Point 4a (named headline base):** temporarily used `const shownBases = chosen;` in `explorationLine` -> `Log.test.tsx` failed at `src/domains/game-shell/components/GameScreen/Log.test.tsx:174` (`expected 'revealed Cultural Relic Fragment on C...' to be 'kept fragment'`). Restored -> 8 passed.
- **Point 4b (old entry grouping):** temporarily changed the grouping key back to place-first (`place ? place... : fact.value ? card...`) -> `Log.test.tsx` failed at `src/domains/game-shell/components/GameScreen/Log.test.tsx:190` (`expected [ ...(2) ] to have a length of 1 but got 2`). Restored -> 8 passed.

#### Files changed in attempt 3

`src/core/triggers.py`, `src/core/cooperative.py`, `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `ActivityPanel/ActivityLine.test.tsx`, `GameScreen/Log.tsx`, `GameScreen/Log.test.tsx`, `tests/test_offers.py`, `tests/test_queued_plays.py`, `tests/factions/test_mahact.py`, `tests/factions/test_deepwrought.py`, `tests/factions/test_arborec.py`; ticket.
