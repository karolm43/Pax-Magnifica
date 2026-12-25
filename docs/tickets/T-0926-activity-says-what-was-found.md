---
id: T-0926
title: Activity on the game screen says what was found, and the card of a map token no longer flickers
status: done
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

status: done. A backend restart picks up the new offer notes and `explore_card` planet/position facts; a frontend reload picks up the list, the short Activity lines and the popover position fix.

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

status: done. Supersedes the note mechanics and the short-Activity details of the first result above.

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

status: done. Rework of points 1-5 from the round-2 review; supersedes the note-label fallback and short-Activity grouping details of `### Attempt 2`.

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
| same, queued resolution | `queued_plays.resolve_next` -> `_resolve_entry` (`queued_plays.py:497`: `faction_components.play` resolves), then `_note_resolved` (`:508`) | hook's own note first, then `_note_resolved` (`queued_played`) | 0 generic; 1 `queued_played` + hook's own `ability_used` (e.g. Thundarian 1) |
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

### Attempt 4

status: done. Rework round 3, one point: two planets that drew the same card. Supersedes "groups exploration facts by card first, place second" of `### Attempt 3`.

- `describeActivity.tsx` `shortFacts` / `explorationLine`: a line belongs to one card on one planet. A reveal without a planet (old `explore_card`) joins the next reveal of the same card, so an old entry stays one line per planet. `attached` goes to the planet it names. `relic_fragment` / `frontier_card` carry no planet: one fact goes to one line, the last draw of that card first (a kept card has left its deck, so it cannot be drawn again).
- Three headlines in the same file lost the second planet too, so the rule did not hold under them:
  - `explore.resolve` marked the reveals of both planets as already said. It now marks only the planet it names, and names the planet of the last reveal of its card, because its result text is the last outcome's (it was the first reveal's planet).
  - `explore.draw` dropped every reveal of its card; now only the one on its own planet.
  - An `update` entry headed by `explore_card` did not name the planet and left a blank line under it; it now names the planet and the blank line is gone.
- The table row of the queued resolution in `### Attempt 3` now has the right order: resolve, then note.

**Open, not changed:** the notice at the top still names a card once per entry (`Notifications/notices.ts`, `said.has(card.id)` in `entryDraft`), so with the same card on two planets it names one planet. Outside this round's point.

#### QA (attempt 4)

- `npx tsc --noEmit -p tsconfig.app.json` -> clean.
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameScreen` -> clean.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameScreen --maxWorkers=2` -> 58 files, **462 passed**.
- `npx vitest --run src/domains/game-shell/components/Notifications --maxWorkers=2` (reads the same headlines) -> **28 passed**.
- **Skipped:** backend tests (nothing under `src/` or `tests/` changed), build, Playwright.

#### Anti-vacuity (attempt 4)

The new cases of `Log.test.tsx` were run before the production change: 6 failed, 8 passed. After it: 14 passed.

- same card, both kept -> `Log.test.tsx:213` (`expected [ Array(1) ] to deeply equal [ ...(2) ]`)
- same card, different fates -> `:230` (same assertion)
- old entry, same card on two planets -> `:248` (same assertion)
- `explore.resolve` headline -> `:274` (`expected 'Red resolved Dyson Sphere on Corneeq ...' to contain 'Resculon'`)
- `explore.draw` headline -> `:276` (`expected [ 'Dyson Sphere attached to Corneeq' ] to deeply equal [ Array(1) ]`)
- `update` headline -> `:290` (`expected 'Red revealed Dyson Sphere (Cultural)' to contain 'Corneeq'`)

#### Files changed in attempt 4

`frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `frontend/src/domains/game-shell/components/GameScreen/Log.test.tsx`; ticket.

### Attempt 5

status: done. The two red tests of the full suite. Supersedes "two notes for one Edict" of `### Attempt 3`.

#### Point 1 - one note for a use that stops half way

The shared rule wrote its generic note as soon as the step changed the state, although the effect was only waiting (Neural Parasite and X-89). Now `triggers.note_visible_use` owes that note while the effect waits. The debt travels with what holds the rest (the follow-up offer's `ctx`, or `pending_destruction.resume`), so it survives save and load. When the rest is done: the card wrote its own note -> nothing more; it wrote none -> the generic one. If the decision lapses or is declined, the note is written only when an earlier step really did something (a card was exhausted).

Three kinds of effect wait, found by recording every note of `tests/factions` and `tests/rulings_general`:

| Kind | Components |
|---|---|
| Paused destruction (`pending_destruction`, X-89) | `technologies:parasite-obs`, `units:ralnel_mech`, `agendas:disarmament`, `leaders:bastionhero`, `technologies:x89c4` |
| Follow-up decision (an offer the card asks itself) | `abilities:edict`, `abilities:scheming`, `breakthroughs:yssarilbt`, `breakthroughs:saarbt`, `breakthroughs:deepwroughtbt`; `agendas:` `absol_hyperlane`, `arms_reduction`, `grant_reallocation`, `incentive`, `minister_policy`, `redistribution`, `shared_research`, `warrant`, `wormhole_recon`, `wormhole_research`, `abolishment`; `genericcards:` `assail`, `enervate`, `seethe`, `siphon`; `leaders:` `argentagent`, `crimsonagent`, `deepwroughthero`, `empyreanagent`, `l1z1xagent`, `mentakagent`, `mentakcommander`, `naaluhero`, `nomadagentmercer`, `ralnelagent`, `sardakkagent`; `promissory_notes:` `blackops`, `favor`, `spynet`; `units:` `keleres_flagship`, `keleres_mech`, `mahact_infantry`, `mahact_infantry2` |
| Marker for a later hook (`active_effects`) | `abilities:liberate`, `breakthroughs:l1z1xbt`, `abilities:scavenge` ("after exploring"), `leaders:mentakhero` (Direct Hit during Sleeper Cell, official and PAX) |

- Queued plays needed no change: `cooperative._accept_component` already skips the note while a deal is queued (`### Attempt 3`).
- The rule cannot see from the state that a marker is only a wait, so the marker says it: `triggers.NOTED_LATER` = the component that notes later. It silences that component only, never a card around it.
- Scavenge after exploring had its note before the trade good and none with it; it is now written with the trade good.
- Crimson Legionnaire II was noted as Legionnaire I next to the generic note of II; the decision now names the card that asked.
- Generic and own note of one component in one test, checked and left, two real moments: Munitions Reserves (paid, then re-rolled), The Reaping, Artuno (set aside, then paid out), Sleeper Cell (first and last ship), Time Warp (played, then purged), PAX Gift of Prescience (received, then returned), PAX Hyperlane (the law's result, then the top voter's ships).

Tests (exact counts): `test_neural_parasite_asks_x89_and_names_the_real_outcome` (not touched); the second card of its kind `test_alarum_paused_by_x89_leaves_one_note_after_the_answer` (X-89 used / declined); a paused card without its own note `test_pax_x89_compensated_disarmament_offer_through_the_api`; follow-ups without their own note, through save and load, `test_tro_without_a_note_of_its_own_is_noted_once_after_the_answer` and `test_tro_is_noted_once_when_its_decision_lapses`; `test_legionnaire_leaves_one_note_for_each_unit_under_its_own_card`. Exact counts added to the existing Liberate, Fealty Uplink, Scavenge, Sleeper Cell, Deorbit Barrage and Ahk Ravin tests.

Two expectations of earlier attempts changed with the rule: `test_edict_follow_up_leaves_one_use_note` (0 notes while the opponent decides, 1 after; was 1 and 2) and `test_deepgloom_scheming_use_leaves_one_note_for_the_decider` (no note when the Yssaril only allow it).

#### Point 2 - Iconoclast

`test_iconoclast_druga_oferta_gasnie_gdy_zabraknie_mecha` now expects exactly one `ability_used` (`p1`, `units:naalu_mech_te`): the accepted first offer placed the mech, the lapsed second one is no use. The reason is in a comment there.

#### Point 3 - tests that look at notes but not at their number (named, not changed)

80 tests check only that a note exists or what the last one says (`any(...)`, `next(...)`, `notes and notes[-1]`, `[-1]`), so a second or an early note would not turn them red. One of them hides a real double line today: `test_pax_fires_of_the_gashlai_runs_while_the_note_is_held` (see Open).

- `tests/factions/test_arborec.py`: `test_mitosis_piechota_na_start_statusu`, `test_mitosis_mech_zamiast_piechoty`
- `tests/factions/test_argent.py`: `test_raid_formation_bez_mysliwcow_uszkadza_statki`
- `tests/factions/test_bastion.py`: `test_liberate_readies_the_planet_with_enough_infantry`, `test_liberate_places_infantry_otherwise`, `test_apollo_notatka_ma_system_ofiare_i_zniszczone_jednostki`, `test_apollo_asks_x89_for_a_ground_force_its_dice_hit`
- `tests/factions/test_cabal.py`: `test_devour_przechwytuje_przeciwnika_w_walce`, `test_vortex_przechwytuje_z_rezerwy`
- `tests/factions/test_deepwrought.py`: `test_wave_function_collapse_valefar_loses_copy`
- `tests/factions/test_empyrean.py`: `test_watcher_anuluje_karte_akcji`
- `tests/factions/test_firmament.py`: `test_plots_within_plots_scores_another_players_secret`, `test_obsidian_neural_parasite_destroys_an_adjacent_infantry`, `test_malevolency_is_revealed_even_with_an_empty_fleet_pool`
- `tests/factions/test_flows_absol.py`: `test_obsidian_leaving_play_asks_for_one_unscored_secret`
- `tests/factions/test_flows_arborec.py`: `test_mitosis_decyzja_na_starcie_statusu`
- `tests/factions/test_flows_argent.py`: `test_pax_trrakan_remote_afb`, `test_pax_trrakan_remote_bombardment`
- `tests/factions/test_flows_bastion.py`: `test_liberate_readies_the_conquered_planet`
- `tests/factions/test_flows_crimson.py`: `test_splicer_opens_the_production_window`
- `tests/factions/test_flows_deepwrought.py`: `test_visionaria_select_participant_pays_and_researches`
- `tests/factions/test_flows_empyrean.py`: `test_watcher_anuluje_karte_rywala`
- `tests/factions/test_flows_firmament.py`: `test_obsidian_neural_parasite_at_the_start_of_the_turn`, `test_pax_malevolency_is_revealed_with_an_empty_fleet_pool`, `test_pax_assail_copies_a_puppet_flagship_at_the_start_of_the_turn`
- `tests/factions/test_flows_generic_cards.py`: `test_pax_enervate_borrows_one_strategic_action_on_reveal`, `test_pax_seethe_captures_a_puppet_planet_on_reveal`
- `tests/factions/test_flows_keleres.py`: `test_artemiris_aktywacja_za_2_wplywu`
- `tests/factions/test_flows_l1z1x.py`: `test_assimilate_i_fealty_uplink_po_inwazji`
- `tests/factions/test_flows_letnev.py`: `test_munitions_oferta_i_przerzut_sam_wyskakuje`
- `tests/factions/test_flows_mahact.py`: `test_edict_po_wygranej_walce`
- `tests/factions/test_flows_mentak.py`: `test_ambush_na_starcie_walki`, `test_pax_moll_terminus_pays_for_destroyed_structures`
- `tests/factions/test_flows_muaat.py`: `test_pax_ember_colossus_answers_the_flagship_ability`, `test_pax_fires_of_the_gashlai_runs_while_the_note_is_held`
- `tests/factions/test_flows_naalu.py`: `test_foresight_po_wlocie_rywala`
- `tests/factions/test_flows_nomad.py`: `test_thundarian_i_temporal_command_suite_w_walce`
- `tests/factions/test_flows_pax_notes.py`: `test_pax_malevolency_status_reveal_returns_a_fleet_token`
- `tests/factions/test_flows_relics.py`: `test_pax_metali_void_armaments_purges_to_roll_per_planetless_system`
- `tests/factions/test_flows_saar.py`: `test_deorbit_barrage_przez_api`
- `tests/factions/test_flows_sardakk.py`: `test_exotrireme_oferta_po_rundzie`
- `tests/factions/test_flows_titans.py`: `test_awaken_po_aktywacji_i_zeton_na_mapie`
- `tests/factions/test_flows_winnu.py`: `test_reclamation_i_reclaimer_po_zdobyciu_mecatol`
- `tests/factions/test_flows_xxcha.py`: `test_peace_accords_po_diplomacy`
- `tests/factions/test_flows_yin.py`: `test_indoctrination_zastepuje_piechote`
- `tests/factions/test_flows_yssaril.py`: `test_mageon_implants_akcja_i_wybor`
- `tests/factions/test_ghost.py`: `test_splicer_jedno_trafienie_w_wybrany_statek`
- `tests/factions/test_hacan.py`: `test_production_biomes_notatka_z_domem`
- `tests/factions/test_jolnar.py`: `test_hylarim_notatka_z_systemem`
- `tests/factions/test_l1z1x.py`: `test_assimilate_excess_asks_x89_for_a_hel_titan`, `test_harrow_notatka_ma_system_i_planete`
- `tests/factions/test_mentak.py`: `test_pillage_notatka_na_dom_obrabowanego`, `test_sleeper_cell_notuje_statki_ktore_postawil`, `test_sleeper_cell_notuje_tylko_statki_ktore_stanely`, `test_sleeper_cell_notuje_system_i_ofiare`, `test_ambush_notuje_statki_ktore_rzucaly`
- `tests/factions/test_naaz.py`: `test_eidolon_flip_obowiazkowy_na_starcie`, `test_eidolon_flip_w_zwyklej_kolejnosci_graczy`, `test_zgrav_po_walce_wraca_do_pojemnosci`, `test_eidolon_maximum_naprawa_po_stronie_obroncy`
- `tests/factions/test_nekro.py`: `test_singularity_po_zniszczeniu_w_walce`
- `tests/factions/test_ralnel.py`: `test_nanomachines_places_a_pds`
- `tests/factions/test_rulings_winnu.py`: `test_struktury_po_akcji_po_kroku_produkcji`
- `tests/factions/test_rulings_yin.py`: `test_indoctrination_raz_na_walke_i_na_kazdej_walce`, `test_moyins_ashes_z_rezerwy_za_piechote_i_trzy_wplywu`
- `tests/factions/test_saar.py`: `test_armageddon_relay`, `test_armageddon_relay_asks_x89_for_planet_infantry`
- `tests/factions/test_sardakk.py`: `test_exotrireme_niszczy_do_2_statkow`
- `tests/factions/test_sol.py`: `test_orbital_drop_zeton_za_dwie_piechoty`
- `tests/factions/test_titans.py`: `test_awaken_zamienia_zeton_na_pds`, `test_tungstantus_trade_good_przed_zaplata`, `test_slumberstate_zeton_w_wiazacej_umowie`
- `tests/factions/test_winnu.py`: `test_reclamation_pusta_rezerwa_bierze_dok_z_planszy`
- `tests/factions/test_xxcha.py`: `test_peace_accords_cudza_planeta_i_wyczerpana`
- `tests/factions/test_yin.py`: `test_devotion_notatka_ma_system_statek_i_ofiare`, `test_van_hauge_niszczy_wszystkie_statki_bez_sil_naziemnych`, `test_indoctrination_notatka_ma_ofiare`, `test_indoctrination_mech_notatka_ma_ofiare_i_mech`
- `tests/factions/test_yssaril.py`: `test_mageon_implants_patrzy_i_bierze`, `test_so_ata_patrzy_po_aktywacji`

#### Found outside the QA list

- `tests/test_pax_agendas_1.py::test_judicial_abolishment_gives_up_with_a_note` was green by chance and turned red. Its search never gave up: the emptied deck is reshuffled from the discard pile, where the Abolishment (a law) already lies, so the card finds itself; the test saw only the early generic note. It now calls the hook with no law anywhere and checks the exact note.
- `tests/test_pax_literal_guard.py`: four counts raised by one (Legionnaire II, Sleeper Cell), the ids are only the names of the notes.

**Open, not changed:**
- PAX Judicial Abolishment can reveal itself when the agenda deck runs out (above). Whether that is right needs a ruling.
- PAX Fires of the Gashlai writes two own notes for one research ("ignored 4 prerequisite(s) of War Sun" and "ignored the war sun upgrade's prerequisites").

#### QA (attempt 5)

- `uv run pytest -q -n 6 tests/factions tests/rulings_general tests/test_offers.py tests/test_cooperative.py tests/test_queued_plays.py tests/test_activity.py tests/test_tickets.py` -> **4186 passed** in 261.04s (before this round: 2 failed, 4171 passed).
- 81 more files of `tests/` that touch notes, offers, active effects or X-89 -> 3539 passed, 4 skipped, 1 failed: the literal guard's Sleeper Cell counts. After the counts were corrected: `tests/test_pax_literal_guard.py tests/test_pax_agendas_1.py` -> **91 passed**. No production code changed after these runs.
- `uv run ruff check src tests` -> clean. `uv run mypy <20 changed files>` -> clean.
- **Skipped:** frontend, `tests/engine`, the full suite (per the brief).

#### Anti-vacuity (attempt 5, point 1)

In `triggers.py` the debt was dropped, follow-ups were allowed to write, and `NOTED_LATER` was ignored -> **17 failed, 507 passed** in the 12 files with these tests:

- `test_firmament.py:805` Neural Parasite: `the note is written once, after the answer`, `assert 2 == 1`
- `test_ralnel.py` Alarum, both answers; `test_sardakk.py` T'ro, all three cases; `test_mahact.py` Edict and both Legionnaire cases; `test_yssaril.py` Deepgloom
- `test_flows_pax_tech.py:416` Disarmament: `assert 1 == 0`
- `test_saar.py:886` Deorbit Barrage: `assert (2 == 1)`; `test_flows_crimson.py:160` Ahk Ravin: `assert 2 == 1`
- markers: `test_bastion.py:310`, `test_l1z1x.py:934`, `test_saar.py:449` (`Left contains one more item`, detail `''`), `test_rulings_mentak.py:658`

Restored (same file hash) -> green, in the QA run above.

#### Files changed in attempt 5

`src/core/triggers.py`, `src/core/destruction.py`, `src/core/hooks/factions/` `bastion.py`, `l1z1x.py`, `mahact.py`, `mentak.py`, `saar.py`; `tests/factions/` `test_bastion.py`, `test_flows_crimson.py`, `test_flows_pax_tech.py`, `test_l1z1x.py`, `test_mahact.py`, `test_naalu.py`, `test_ralnel.py`, `test_rulings_mentak.py`, `test_saar.py`, `test_sardakk.py`, `test_yssaril.py`; `tests/test_pax_agendas_1.py`, `tests/test_pax_literal_guard.py`; ticket.

### Attempt 6

status: done. The two gaps the reviews left in the owed note of `### Attempt 5`; only `triggers.py` and `tests/test_offers.py` changed.

#### Point 1 - the debt is settled once, when its offer is really gone

- One helper, `triggers._settle_gone(state, gone)`: every place that removes an offer from `pending_offers` or `declined_offers` calls it after the removal. Its docstring names the exceptions, which keep the debt: `accept_offer` (the answer settles it), `decline_offer` and `_reopen_for_decliners` (the offer moves between the two lists), `park_offers` (the caller offers it again).
- **1a:** a declined offer keeps its debt while it may come back. It is settled in `_clear_declined` (the window closes or a new one opens), or at once when the offer was declined outside a window. A debt held by a declined offer, or by a paused destruction of the same use, also stops another piece of that use from writing the note early.
- **1b:** `withdraw_component_offers`, `drop_player_offers`, `drop_offers` and `drop_all_offers` share `_drop_offers_where`, which settles. `restore_offers` settles what it does not offer again. The same loss was in `_reopen_for_decliners` (a declined offer that can no longer come back), `set_aside_offer` and `take_offer`; they call the helper too.
- A purge withdraws pending offers only, as before: an offer of that card already declined stays in its list, so its note comes when the window ends.

Tests in `tests/test_offers.py`, each with and without a real first step: declined, another player resolves, back, accepted -> 1 note; declined and never back -> 1 or 0; removed by purge, elimination, a dropped window or the God-Mode skip, both pending and already declined -> 1 or 0; not offered again after parking -> 1 or 0.

#### Point 2 - no parsing on the ordinary path

`note_visible_use` first asks `_may_wait`, which reads live objects only: a paused destruction, a `NOTED_LATER` marker of this component, a follow-up offer of this component. Only after a yes, or when a debt was handed in, is the state JSON parsed. The plain text comparison "did anything change" stays; it is older than this ticket.

| Bot test file | | Before | After |
|---|---|---|---|
| `test_legal_windows.py` | pytest time, 3 runs | 15.20 / 15.09 / 14.55 s | 6.42 / 14.04 / 12.82 s |
| | JSON parses in 60 calls | 37 | 15 |
| | time inside `note_visible_use`, 2 runs | 19 / 21 ms | 17 / 40 ms |
| `test_simulate.py` | JSON parses in 105 calls | 54 | 4 |
| | time inside `note_visible_use`, 1 run | 65 ms | 48 ms |

The parse counts are the reliable numbers. The times are not: other work ran on the machine during the "after" runs (`test_simulate.py` as a whole took 87 s before and 201 s after). The function took well under 0.1 % of `test_simulate.py` before the change, so no visible speed-up of the bots should be expected.

#### Known limits

- `ability_notes` keeps the last 30 notes. If a card's own note has already fallen out of the list when its debt is settled, a generic one is added.
- Two uses of one component by one player that start at the same note number count as one use.
- A first step that only opens an exploration counts as a real step.

#### QA (attempt 6)

- `uv run pytest -q -n 6 tests/test_offers.py tests/test_cooperative.py tests/test_queued_plays.py tests/test_activity.py tests/factions tests/rulings_general tests/engine/test_legal_windows.py tests/test_tickets.py` -> **4257 passed** in 352.75s.
- 81 more files of `tests/` that touch offers, purges, elimination or notes -> **3623 passed**.
- `uv run ruff check src tests` -> clean. `uv run mypy <21 changed files>` -> clean.
- **Skipped:** the full suite and the frontend (per the brief). `test_fuzz_games.py` was tried for the timing and stopped after 10 minutes without a result.

#### Anti-vacuity (attempt 6)

- **1a**, `decline_offer` settling at once again -> 3 failed, 39 passed: `test_a_declined_follow_up_that_comes_back_leaves_one_note[1]` (`test_offers.py:272`, `assert 1 == 0`), `test_a_declined_follow_up_is_noted_at_the_end_only_after_a_real_step[1]` (`:284`, same), `test_a_removed_follow_up_settles_the_note_it_owes[purge-True-1]` (`:318`, same).
- **1b**, no settling in `_drop_offers_where` and `restore_offers` -> 8 failed, 34 passed: seven cases of `test_a_removed_follow_up_settles_the_note_it_owes` (`:318`, `assert 0 == 1`) and `test_a_follow_up_that_cannot_be_offered_again_settles_its_note[1]` (`:329`, same).
- Restored both times (same file hash) -> 42 passed, and the QA run above.

#### Files changed in attempt 6

`src/core/triggers.py`, `tests/test_offers.py`; ticket.
