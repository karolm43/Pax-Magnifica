# Decision windows: 464 saved games opened in the UI, 2026-12-09

Ticket: T-0256. Finds and records only; nothing in `frontend/src/` or `src/` was changed. A broken
window here is a finding for the morning, not something this run repaired.

Every decision-window save from the three night indexes was loaded through the real
`POST /saves/load`, opened in the real UI and photographed at 1920×1080 and 1366×768:

| Index | Keys | Saves |
|---|---|---|
| `fuzz_reports/windows/official/index.json` (T-0252) | 96 | 187 |
| `fuzz_reports/windows/flows/index.json` (T-0258) | 57 | 100 |
| `fuzz_reports/windows/pax/index.json` (T-0253) | 92 | 177 |
| **Total** | **245 key entries / 104 distinct key strings** | **464** |

- **464 tests, all passed, 0 saves failed to load.**
- **928 screenshots** (934 MB) in `fuzz_reports/windows/shots/<content>/`.
- **Gallery:** `fuzz_reports/windows/shots/index.html` — one row per key, both sizes side by side,
  the failed checks in red above the pictures, the reached/never-reached decision kinds at the top.
- **870 of 928 screens and 231 of 245 key entries have at least one finding.**
  Almost all of them are the same two things: text under 12 px, and the strategy-primary window
  being an unnamed dialog.

## Run

```
cd frontend
npm run e2e:windows     # playwright test -c e2e/audit/playwright.audit.config.ts && node e2e/audit/gallery.mjs
```

- 464 tests at one worker took **59.1 min** while a 6-job greedy arena run (T-0257) shared the CPU.
  The dev server + one shared browser context keep each save at ~6-9 s (load 0.5-0.9 s, fresh
  document ~1.5 s, layout settle ~1-2 s, two screenshots).
- After the sweep, 47 saves were re-run (6.4 min) to record the *URLs* of the failed requests — the
  browser's console line "Failed to load resource" carries no URL. Those sidecars carry
  `failed_requests`; the gallery prints them instead of the generic console line.
- The saved games are copied into the E2E backend's temporary saves directory by
  `scripts/e2e_server.py --seed-saves`; the user's `saves/` is never read or written.
- The backend runs in **local (host) mode**: every seat's decision window is visible on screen, so
  the index `seat` is recorded in the sidecars and the gallery but not used to switch seats.

### What one test does

1. `POST /bot/saves/load` on the E2E backend (the proxy path the "Load game" menu uses). A save
   whose `game_content` is PAX is re-keyed by the server's own `AppContext.registry_for(content
   set)`, so PAX saves do not crash under the official registry (the FLOW_WINDOWS warning).
2. `page.goto("/game")` — a fresh document per save, so no reveal watcher, cinematic or stale panel
   of the previous game can leak into the shot.
3. Wait for the decision windows to stop moving (`rect` stable for two samples), then at 1920×1080
   and 1366×768:
   - the window is visible, inside the viewport;
   - nothing else covers it at its centre or at its primary button (`document.elementFromPoint`);
     another *decision window* on top counts as stacking, not as an obstruction;
   - it has an accessible name (`aria-label`/`aria-labelledby`), a visible title (a heading,
     a title-ish element, or the name shown as text) and at least one enabled action (button, link
     or draggable card);
   - no text inside is clipped (`scrollWidth`/`scrollHeight` on `overflow: hidden/clip` boxes) and
     no text is under 12 px;
   - no JS error and no console error (the shared `watchErrors` collector from `e2e/fixtures.ts`).
4. Screenshot the viewport to `shots/<content>/<save>__<width>.png` and write the checks to
   `<save>__<width>.json` (the gallery and this report are built from those sidecars).

`adminFastMode` (Settings → Testing: no intro/replay/cinematic), the persisted "tips off" flag and
`prefers-reduced-motion: reduce` are set before the app boots, so a shot shows the window at rest.
The windows are found by their own DOM markers: `data-decision-zone` (`DecisionFrame`), the
`data-phase-window`/`data-fullscreen-overlay` roots, `data-reaction-banner`, `role="dialog"` and the
strategy-card table; the expected surface of each key is asserted with a selector derived from
`_primary_surface` in `tests/engine/fuzz.py`.

## Findings

### 1. Text under 12 px in every kind of window (1,246 windows; 870 of 928 screens)

The single biggest finding: most secondary text in the UI is **10-11.7 px**. Counted per text
element inside the checked windows:

| Size | Samples | Typical text |
|---|---|---|
| 11 px | 2,857 | `?` (help icons), `vs`, `Primary`, `Unit`, `1 Bombardment`, `Victor`, `no prerequisites` |
| 10.83 px | 282 | `Waiting for reactions...`, `You've passed (the engine passes for you...)` |
| 11.5 px | 264 | `built 0` / `queued 0` / `free 2` (production), `base`, `no prerequisites` |
| 11.52 px | 196 | `Secrets`, `Custodians`, `Objectives`, `choosing…`, `waiting` (setup progress) |
| 10 px | 80 | `Status phase`, `Tactical action`, step counters `2/1`, `0/0` |
| 11.67 px | 66 | `picking…` (strategy picker) |
| 9 px | 10 | card-cost badges |

Affected windows include every one of the 16 reachable surfaces: battle, invasion, production,
exploration, agenda, status, strategy, setup, research overlay, capacity/fleet-pool modals, the
reaction/Sabotage banners, the transaction table and the decision frames. This is a design-system
question (the base font scale), not a per-window bug.

### 2. The strategy-primary window is a dialog with no accessible name (136 screens)

Whenever `pendingStrategy` is shown as a floating window, it is an `AppModal` **without a `title`**
(`StrategyPrimaryStepModal.tsx`: `<AppModal floating opened minimizable={label}>`): the card header
inside is visible, but the dialog itself has no `aria-label`/`aria-labelledby`, so a screen reader
announces just "dialog". 104 of the 136 are `pendingStrategy=*` keys (`choose_speaker`,
`choose_free_players`, `agenda_order`, `distribute`, `spend_influence`, `ready_planets`,
`score_and_draw`, `choose_dock`, `choose_option`, `redistribute_before/after`); the other 32 are the
same window open while a reaction pause/offers state is the key's primary surface.

### 3. Reaction and Sabotage banners have no visible title (132 screens)

`ReactionPauseBanner`/`HeldPlayBanner` show their text ("X played Y", the card text, "Waiting for
reactions...") under a screen-reader label ("Reaction window" / "Sabotage window") that never
appears as visible text, and the frames contain no heading. The window is readable, but a sighted
player gets no title. The named primary dialogs (`Warfare - primary`, `Construction - primary`,
`Diplomacy - primary`, 54 screens) have the same mismatch: their accessible name is not the visible
card title.

### 4. Windows with no enabled action (100 screens) — all in "nothing to do" states

- **88** reaction/Sabotage banners where this seat has already passed: the banner says "You've
  passed..." / "Waiting for reactions..." and offers no button (only the shared +10 s "More time"
  where it applies). Correct behaviour, listed for completeness.
- **12** `status=COMPLETE` screens: the status panel has no button; the speaker's "Next phase" lives
  in the turn controls on the right. The window itself offers nothing.

### 5. Clipped text (107 windows)

- **33** in `Technology research`: technology/faction names truncated inside their chips
  (`AI Development Algorithm` 156 px in 151 px, `X-89 Bacterial Weapon ΩΩ` 157 in 138,
  `Hybrid Crystal Fighter I` 141 in 118).
- **20** in the unnamed strategy-primary dialog: rule texts truncated at 35 px height
  (`When a player produces ground forces...` 434×53 in 434×35, `After 1 or more of your units use...`
  434×70 in 434×35).
- The rest are hand-card hints and combat headers cut at 13-19 px
  (`Coup d'Etat` 56×26 in 56×13, `301 · Ordinian · Ordinian/Revelation` 306 in 250).

### 6. A covering element over the primary action (9 screens, all at 1366×768)

- **7 ×** the collapsed "Decisions" pill (`span "Decisions"`) sits over the right-hand buttons of the
  reaction/Sabotage banner at 1366 — `primary action: span "Decisions"`.
- **1 ×** `Decision: The Stillness of Stars` (`pendingWindow=REACTION|reactionPause=economy...`): the
  action-phase header (`header "Action phase…"`) covers the window centre and a `path` (map route)
  covers its primary action.
- **1 ×** `status=SCORE_OBJECTIVES` (pax): a `div` covers the status window's primary action.

### 7. One window does not fit the 1366×768 viewport

`pendingWindow=REACTION|reactionPause=phase.end` (official, `pendingWindow-REACTION-reactionPause-phase.end-…official-combat-seed10.db`):
`Decision: Imperial Arbiter` is 460×707 at y=210 → bottom 917, 149 px below the 768 px viewport.

### 8. No invasion window for a "simple" invasion (4 keys, 8 saves) — by design

`activeInvasion=COMMIT` and `activeInvasion=ESTABLISH` in `official` and `pax` show **no** full-screen
`InvasionOverlay`. The saves are trivial invasions (no planet owner, no defenders: `/tactical/invasion`
returns `active: true, simple: true`), and `InvasionOverlay` deliberately returns `null` for
`view.simple`, letting the attacker resolve Commit → Establish from the Tactical action panel (the
shot shows that panel with "The invasion is in progress. Finish or skip it first."). The sweep
asserts the full window, so these keys are reported as "no window"; not a regression.

### 9. Console / network errors

- **64 screens (official/flows/pax) × 404 `GET /static/extra/production_bg.jpg`** — the production
  window's backdrop image is not installed on this machine. Graphics and fonts live outside the repo
  (`AGENTS.md`), so a missing image is expected here; no other window depends on it.
- **6 screens (1 flows save)** × 422 `GET /bot/relic/playable?player_id=p1` —
  `{"detail": "Unknown relic: absol_dynamiscore"}`. The save is PAX and seat `p1` owns the relic;
  the id resolves through `absol.json`, whose source `absol` is **not** in
  `assets/enabled_sources.json`, so the app's PAX registry cannot read it (the flow harness that
  wrote the save enables more sources than the shipped install). A snapshot/registry mismatch, not a
  window defect — but it shows the UI logging a console error on a real save.
- No JS `pageerror` was recorded in any of the 928 screens.

## Keys with a finding

Every key that failed at least one check, with the failed check and how often it failed there (a
screen with two windows can count the same check twice). `no-tiny-font` appears on nearly every key
because of finding 1; the structural ones (`no window`, `expected surface missing`, `not-covered`,
`accessible-name`, `in-viewport`, `no-clipped-text`) are the actionable rows. Screenshots and the
exact detail per save are in the gallery (`shots/index.html`, ids `#<content>-<key>`).

| Key | Content | Saves | Failed check(s) |
|---|---|---|---|
| `activeCombat=ground.DONE` | official | 2 | no-tiny-font (8) |
| `activeCombat=ground.ROLL` | official | 2 | no-tiny-font (8) |
| `activeCombat=space.AFB` | official | 2 | no-tiny-font (4) |
| `activeCombat=space.DONE` | official | 2 | no-tiny-font (4) |
| `activeCombat=space.RETREAT` | official | 2 | no-tiny-font (4) |
| `activeCombat=space.ROLL` | official | 2 | no-tiny-font (4) |
| `activeExploration` | official | 2 | no-tiny-font (4) |
| `activeInvasion=BOMBARDMENT` | official | 2 | no-tiny-font (4) |
| `activeInvasion=COMMIT` | official | 2 | expected surface missing (4), no window (4) |
| `activeInvasion=ESTABLISH` | official | 2 | expected surface missing (4), no window (4) |
| `activeInvasion=GROUND_COMBAT` | official | 2 | no-tiny-font (4) |
| `activeInvasion=SPACE_CANNON_DEFENSE` | official | 2 | no-tiny-font (4) |
| `agendaPhase=COMPLETE` | official | 2 | no-tiny-font (4) |
| `agendaPhase=COUNTED` | official | 2 | no-tiny-font (4) |
| `agendaPhase=RESOLVED` | official | 2 | no-tiny-font (4) |
| `agendaPhase=REVEAL` | official | 2 | no-tiny-font (4) |
| `agendaPhase=TIEBREAK` | official | 2 | no-tiny-font (4) |
| `agendaPhase=VOTE` | official | 2 | no-tiny-font (4) |
| `heldPlay` | official | 2 | enabled-action (4) |
| `heldPlay\|pendingWindow=COMBAT_ASSIGN_HITS` | official | 2 | enabled-action (2), no-tiny-font (4), visible-title (2) |
| `heldPlay\|pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=unit.sustain_damage.after` | official | 2 | no-tiny-font (8), visible-title (4) |
| `heldPlay\|pendingWindow=COMBAT_RETREAT` | official | 2 | enabled-action (2), no-tiny-font (4), visible-title (2) |
| `heldPlay\|pendingWindow=FLEET_POOL` | official | 1 | enabled-action (2), no-tiny-font (2) |
| `heldPlay\|pendingWindow=REACTION` | official | 2 | no-tiny-font (4), visible-title (4) |
| `heldPlay\|pendingWindow=REACTION\|reactionPause=combat.won.after` | official | 2 | enabled-action (4), no-tiny-font (8) |
| `heldPlay\|pendingWindow=SPACE_CANNON` | official | 2 | enabled-action (4) |
| `heldPlay\|pendingWindow=STRATEGY_SECONDARY` | official | 2 | no-tiny-font (4), visible-title (4) |
| `heldPlay\|reactionPause=combat.won.after` | official | 2 | enabled-action (4), no-tiny-font (8) |
| `heldPlay\|reactionPause=economy.commodities_replenished.when` | official | 2 | enabled-action (2), no-tiny-font (4), visible-title (2) |
| `heldPlay\|reactionPause=phase.end` | official | 1 | no-tiny-font (2), visible-title (2) |
| `heldPlay\|reactionPause=strategy.action.when` | official | 2 | accessible-name (2), enabled-action (4), visible-title (6) |
| `heldPlay\|reactionPause=unit.sustain_damage.after` | official | 2 | enabled-action (2), no-tiny-font (8), visible-title (2) |
| `pendingOffers=generic` | official | 2 | no-tiny-font (4) |
| `pendingOffers=research` | official | 2 | no-tiny-font (8) |
| `pendingStrategy=activate_system` | official | 2 | visible-title (4) |
| `pendingStrategy=agenda_order` | official | 2 | accessible-name (4) |
| `pendingStrategy=choose_dock` | official | 2 | accessible-name (4) |
| `pendingStrategy=choose_free_players` | official | 2 | accessible-name (4) |
| `pendingStrategy=choose_option` | official | 2 | accessible-name (4) |
| `pendingStrategy=choose_speaker` | official | 2 | accessible-name (4) |
| `pendingStrategy=choose_system` | official | 2 | visible-title (4) |
| `pendingStrategy=distribute` | official | 2 | accessible-name (4) |
| `pendingStrategy=place_structure` | official | 2 | visible-title (4) |
| `pendingStrategy=place_structure_2` | official | 2 | visible-title (4) |
| `pendingStrategy=ready_planets` | official | 2 | accessible-name (4) |
| `pendingStrategy=redistribute_after` | official | 2 | accessible-name (4) |
| `pendingStrategy=redistribute_before` | official | 2 | accessible-name (4) |
| `pendingStrategy=research` | official | 2 | no-tiny-font (4) |
| `pendingStrategy=research_paid` | official | 2 | no-tiny-font (4) |
| `pendingStrategy=score_and_draw` | official | 2 | accessible-name (4) |
| `pendingStrategy=spend_influence` | official | 2 | accessible-name (4) |
| `pendingStrategy=tactical_action` | official | 2 | visible-title (4) |
| `pendingWindow=CAPACITY` | official | 2 | no-tiny-font (6) |
| `pendingWindow=CAPACITY\|reactionPause=combat.won.after` | official | 2 | no-tiny-font (12) |
| `pendingWindow=CAPACITY\|reactionPause=unit.sustain_damage.after` | official | 2 | enabled-action (2), no-tiny-font (6) |
| `pendingWindow=COMBAT_ASSIGN_HITS` | official | 2 | no-tiny-font (4) |
| `pendingWindow=COMBAT_ASSIGN_HITS\|productionGrant` | official | 1 | no-tiny-font (4) |
| `pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=unit.sustain_damage.after` | official | 2 | no-tiny-font (8) |
| `pendingWindow=COMBAT_RETREAT` | official | 2 | no-tiny-font (4) |
| `pendingWindow=COMBAT_RETREAT\|productionGrant` | official | 1 | no-tiny-font (4) |
| `pendingWindow=FLEET_POOL` | official | 2 | no-tiny-font (4), visible-title (2) |
| `pendingWindow=FLEET_POOL\|productionGrant` | official | 2 | no-tiny-font (8) |
| `pendingWindow=FLEET_POOL\|reactionPause=combat.won.after` | official | 2 | no-tiny-font (12) |
| `pendingWindow=FLEET_POOL\|reactionPause=economy.commodities_replenished.when` | official | 2 | no-tiny-font (8) |
| `pendingWindow=REACTION` | official | 2 | accessible-name (2), no-tiny-font (2) |
| `pendingWindow=REACTION\|productionGrant` | official | 2 | no-tiny-font (8) |
| `pendingWindow=REACTION\|reactionPause=combat.won.after` | official | 2 | enabled-action (4), no-tiny-font (4) |
| `pendingWindow=REACTION\|reactionPause=economy.commodities_replenished.when` | official | 2 | accessible-name (4), no-tiny-font (4) |
| `pendingWindow=REACTION\|reactionPause=phase.end` | official | 1 | in-viewport (1), no-tiny-font (2), not-covered (1) |
| `pendingWindow=REACTION\|setup=CUSTODIANS` | official | 2 | no-tiny-font (12) |
| `pendingWindow=REACTION\|setup=OBJECTIVES` | official | 2 | no-tiny-font (12) |
| `pendingWindow=REACTION\|setup=SECRETS` | official | 2 | no-tiny-font (12) |
| `pendingWindow=SPACE_CANNON` | official | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY` | official | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY\|productionGrant` | official | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=economy.commodities_replenished.when` | official | 2 | no-tiny-font (8) |
| `phase=strategy` | official | 2 | no-tiny-font (4) |
| `productionGrant` | official | 2 | no-tiny-font (4) |
| `reactionPause=combat.won.after` | official | 2 | enabled-action (2), no-tiny-font (6) |
| `reactionPause=economy.commodities_replenished.when` | official | 2 | accessible-name (2), no-tiny-font (4) |
| `reactionPause=phase.end` | official | 2 | no-tiny-font (4) |
| `reactionPause=strategy.action.when` | official | 2 | accessible-name (2), enabled-action (4), no-tiny-font (2) |
| `reactionPause=unit.sustain_damage.after` | official | 2 | no-tiny-font (8) |
| `setup=CUSTODIANS` | official | 2 | no-tiny-font (8) |
| `setup=OBJECTIVES` | official | 2 | no-tiny-font (8) |
| `setup=SECRETS` | official | 2 | no-tiny-font (8) |
| `status=COMPLETE` | official | 2 | enabled-action (4) |
| `status=REDISTRIBUTE` | official | 2 | no-tiny-font (4) |
| `status=SCORE_OBJECTIVES` | official | 2 | no-tiny-font (4) |
| `tacticalStep=PRODUCTION` | official | 2 | no-tiny-font (4) |
| `thundersEdge=ingress` | official | 2 | no-tiny-font (2) |
| `activeCombat=ground.DONE` | flows | 2 | no-tiny-font (6) |
| `activeCombat=ground.ROLL` | flows | 2 | no-tiny-font (8) |
| `activeCombat=space.AFB` | flows | 2 | no-tiny-font (4) |
| `activeCombat=space.DONE` | flows | 2 | no-tiny-font (4) |
| `activeCombat=space.RETREAT` | flows | 2 | no-tiny-font (4) |
| `activeCombat=space.ROLL` | flows | 2 | no-tiny-font (4) |
| `activeExploration` | flows | 2 | no-tiny-font (4) |
| `activeInvasion=BOMBARDMENT` | flows | 2 | no-tiny-font (4) |
| `activeInvasion=COMMIT` | flows | 2 | no-tiny-font (4) |
| `activeInvasion=ESTABLISH` | flows | 2 | no-tiny-font (4) |
| `activeInvasion=GROUND_COMBAT` | flows | 2 | no-tiny-font (4) |
| `activeInvasion=SPACE_CANNON_DEFENSE` | flows | 2 | no-tiny-font (4) |
| `agendaPhase=COUNTED` | flows | 2 | no-tiny-font (4) |
| `agendaPhase=RESOLVED` | flows | 2 | no-tiny-font (4) |
| `agendaPhase=REVEAL` | flows | 2 | no-tiny-font (4) |
| `agendaPhase=TIEBREAK` | flows | 2 | no-tiny-font (4) |
| `agendaPhase=VOTE` | flows | 2 | no-tiny-font (4) |
| `heldPlay\|reactionPause=unit.sustain_damage.after` | flows | 1 | enabled-action (2), no-tiny-font (4) |
| `pendingOffers=generic` | flows | 2 | no-tiny-font (4) |
| `pendingOffers=research` | flows | 1 | no-tiny-font (4) |
| `pendingStrategy=agenda_order` | flows | 1 | accessible-name (2) |
| `pendingStrategy=choose_free_players` | flows | 1 | accessible-name (2) |
| `pendingStrategy=choose_speaker` | flows | 1 | accessible-name (2) |
| `pendingStrategy=choose_system` | flows | 1 | visible-title (2) |
| `pendingStrategy=distribute` | flows | 1 | accessible-name (2) |
| `pendingStrategy=ready_planets` | flows | 1 | accessible-name (2) |
| `pendingStrategy=research` | flows | 2 | no-tiny-font (4) |
| `pendingStrategy=research_paid` | flows | 2 | no-tiny-font (4) |
| `pendingStrategy=score_and_draw` | flows | 1 | accessible-name (2) |
| `pendingStrategy=spend_influence` | flows | 2 | accessible-name (4) |
| `pendingWindow=COMBAT_ASSIGN_HITS` | flows | 2 | no-tiny-font (4) |
| `pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=unit.sustain_damage.after` | flows | 2 | enabled-action (2), no-tiny-font (6) |
| `pendingWindow=COMBAT_RETREAT` | flows | 2 | no-tiny-font (4) |
| `pendingWindow=COMBAT_RETREAT\|productionGrant` | flows | 1 | no-tiny-font (4) |
| `pendingWindow=FLEET_POOL` | flows | 2 | no-tiny-font (4) |
| `pendingWindow=REACTION` | flows | 2 | no-tiny-font (4) |
| `pendingWindow=REACTION\|reactionPause=economy.commodities_replenished.when` | flows | 1 | accessible-name (2), no-tiny-font (2) |
| `pendingWindow=SPACE_CANNON` | flows | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY` | flows | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=economy.commodities_replenished.when` | flows | 1 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=strategy.action.when` | flows | 2 | enabled-action (4), no-tiny-font (4) |
| `phase=strategy` | flows | 2 | no-tiny-font (4) |
| `productionGrant` | flows | 2 | no-tiny-font (4) |
| `reactionPause=combat.won.after` | flows | 1 | no-tiny-font (4) |
| `reactionPause=economy.commodities_replenished.when` | flows | 2 | accessible-name (4), no-tiny-font (4) |
| `reactionPause=phase.end` | flows | 1 | no-tiny-font (4) |
| `reactionPause=strategy.action.when` | flows | 2 | accessible-name (4), enabled-action (4) |
| `reactionPause=unit.sustain_damage.after` | flows | 2 | enabled-action (2), no-tiny-font (8) |
| `setup=SECRETS` | flows | 2 | no-tiny-font (8) |
| `status=COMPLETE` | flows | 2 | enabled-action (4) |
| `status=REDISTRIBUTE` | flows | 2 | no-tiny-font (4) |
| `status=SCORE_OBJECTIVES` | flows | 2 | no-tiny-font (4) |
| `tacticalStep=PRODUCTION` | flows | 2 | no-tiny-font (4) |
| `transactionTables` | flows | 2 | no-tiny-font (4) |
| `activeCombat=ground.DONE` | pax | 2 | no-tiny-font (6) |
| `activeCombat=ground.ROLL` | pax | 2 | no-tiny-font (8) |
| `activeCombat=space.AFB` | pax | 2 | no-tiny-font (4) |
| `activeCombat=space.DONE` | pax | 2 | no-tiny-font (4) |
| `activeCombat=space.RETREAT` | pax | 2 | no-tiny-font (4) |
| `activeCombat=space.ROLL` | pax | 2 | no-tiny-font (4) |
| `activeExploration` | pax | 2 | no-tiny-font (4) |
| `activeInvasion=BOMBARDMENT` | pax | 2 | no-tiny-font (4) |
| `activeInvasion=COMMIT` | pax | 2 | expected surface missing (4), no window (4) |
| `activeInvasion=ESTABLISH` | pax | 2 | expected surface missing (4), no window (4) |
| `activeInvasion=GROUND_COMBAT` | pax | 2 | no-tiny-font (4) |
| `activeInvasion=SPACE_CANNON_DEFENSE` | pax | 2 | no-tiny-font (4) |
| `agendaPhase=COMPLETE` | pax | 2 | no-tiny-font (4) |
| `agendaPhase=COUNTED` | pax | 2 | no-tiny-font (4) |
| `agendaPhase=RESOLVED` | pax | 2 | no-tiny-font (4) |
| `agendaPhase=REVEAL` | pax | 2 | no-tiny-font (4) |
| `agendaPhase=TIEBREAK` | pax | 2 | no-tiny-font (4) |
| `agendaPhase=VOTE` | pax | 2 | no-tiny-font (4) |
| `heldPlay` | pax | 2 | enabled-action (4) |
| `heldPlay\|pendingWindow=CAPACITY\|reactionPause=unit.sustain_damage.after` | pax | 1 | no-tiny-font (5), not-covered (1), visible-title (2) |
| `heldPlay\|pendingWindow=COMBAT_ASSIGN_HITS` | pax | 2 | enabled-action (4), no-tiny-font (6) |
| `heldPlay\|pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=unit.sustain_damage.after` | pax | 2 | enabled-action (2), no-tiny-font (8), visible-title (2) |
| `heldPlay\|pendingWindow=COMBAT_RETREAT` | pax | 2 | no-tiny-font (4), visible-title (4) |
| `heldPlay\|pendingWindow=FLEET_POOL` | pax | 1 | enabled-action (2), no-tiny-font (2) |
| `heldPlay\|pendingWindow=REACTION` | pax | 2 | no-tiny-font (2), visible-title (6) |
| `heldPlay\|pendingWindow=REACTION\|reactionPause=economy.commodities_replenished.when` | pax | 1 | enabled-action (2), no-tiny-font (2), not-covered (2) |
| `heldPlay\|pendingWindow=SPACE_CANNON` | pax | 2 | enabled-action (4) |
| `heldPlay\|pendingWindow=STRATEGY_SECONDARY` | pax | 2 | no-tiny-font (4), visible-title (4) |
| `heldPlay\|pendingWindow=STRATEGY_SECONDARY\|reactionPause=strategy.action.when` | pax | 1 | no-tiny-font (2), visible-title (4) |
| `heldPlay\|reactionPause=economy.commodities_replenished.when` | pax | 2 | enabled-action (4), no-tiny-font (4), visible-title (2) |
| `heldPlay\|reactionPause=strategy.action.when` | pax | 2 | accessible-name (2), enabled-action (4), visible-title (6) |
| `heldPlay\|reactionPause=unit.sustain_damage.after` | pax | 2 | enabled-action (2), no-tiny-font (8), visible-title (2) |
| `pendingOffers=generic` | pax | 2 | accessible-name (2), no-tiny-font (2) |
| `pendingOffers=generic+hyperlane` | pax | 1 | no-tiny-font (2) |
| `pendingOffers=generic+research` | pax | 1 | no-tiny-font (2) |
| `pendingOffers=research` | pax | 2 | no-tiny-font (8) |
| `pendingStrategy=activate_system` | pax | 2 | visible-title (4) |
| `pendingStrategy=agenda_order` | pax | 2 | accessible-name (4) |
| `pendingStrategy=choose_dock` | pax | 2 | accessible-name (4) |
| `pendingStrategy=choose_free_players` | pax | 2 | accessible-name (4) |
| `pendingStrategy=choose_option` | pax | 2 | accessible-name (4) |
| `pendingStrategy=choose_speaker` | pax | 2 | accessible-name (4) |
| `pendingStrategy=choose_system` | pax | 2 | visible-title (4) |
| `pendingStrategy=distribute` | pax | 2 | accessible-name (4) |
| `pendingStrategy=place_structure` | pax | 2 | visible-title (4) |
| `pendingStrategy=place_structure_2` | pax | 2 | visible-title (4) |
| `pendingStrategy=ready_planets` | pax | 2 | accessible-name (4) |
| `pendingStrategy=redistribute_after` | pax | 2 | accessible-name (4) |
| `pendingStrategy=redistribute_before` | pax | 2 | accessible-name (4) |
| `pendingStrategy=research` | pax | 2 | no-tiny-font (4) |
| `pendingStrategy=research_paid` | pax | 2 | no-tiny-font (4) |
| `pendingStrategy=score_and_draw` | pax | 2 | accessible-name (4) |
| `pendingStrategy=spend_influence` | pax | 2 | accessible-name (4) |
| `pendingStrategy=tactical_action` | pax | 2 | visible-title (4) |
| `pendingWindow=CAPACITY` | pax | 2 | no-tiny-font (6) |
| `pendingWindow=CAPACITY\|reactionPause=unit.sustain_damage.after` | pax | 2 | no-tiny-font (9), not-covered (1) |
| `pendingWindow=COMBAT_ASSIGN_HITS` | pax | 2 | no-tiny-font (4) |
| `pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=unit.sustain_damage.after` | pax | 2 | no-tiny-font (8) |
| `pendingWindow=COMBAT_RETREAT` | pax | 2 | no-tiny-font (4) |
| `pendingWindow=COMBAT_RETREAT\|reactionPause=economy.commodities_replenished.when` | pax | 1 | no-tiny-font (4) |
| `pendingWindow=FLEET_POOL` | pax | 2 | no-tiny-font (4), visible-title (2) |
| `pendingWindow=FLEET_POOL\|productionGrant` | pax | 2 | no-tiny-font (8) |
| `pendingWindow=FLEET_POOL\|reactionPause=economy.commodities_replenished.when` | pax | 2 | no-tiny-font (8) |
| `pendingWindow=REACTION` | pax | 2 | no-tiny-font (4) |
| `pendingWindow=REACTION\|productionGrant` | pax | 2 | no-tiny-font (8) |
| `pendingWindow=REACTION\|reactionPause=economy.commodities_replenished.when` | pax | 2 | accessible-name (4), no-tiny-font (4) |
| `pendingWindow=REACTION\|setup=CUSTODIANS` | pax | 2 | no-tiny-font (12) |
| `pendingWindow=REACTION\|setup=OBJECTIVES` | pax | 2 | no-tiny-font (12) |
| `pendingWindow=REACTION\|setup=SECRETS` | pax | 2 | no-tiny-font (12) |
| `pendingWindow=SPACE_CANNON` | pax | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY` | pax | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY\|productionGrant` | pax | 2 | no-tiny-font (4) |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=economy.commodities_replenished.when` | pax | 2 | no-tiny-font (8) |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=strategy.action.when` | pax | 2 | no-tiny-font (4), visible-title (4) |
| `phase=strategy` | pax | 2 | no-tiny-font (4) |
| `productionGrant` | pax | 2 | no-tiny-font (4) |
| `reactionPause=economy.commodities_replenished.when` | pax | 2 | accessible-name (2), no-tiny-font (4) |
| `reactionPause=strategy.action.when` | pax | 2 | enabled-action (4), no-tiny-font (4) |
| `reactionPause=unit.sustain_damage.after` | pax | 2 | no-tiny-font (8) |
| `setup=CUSTODIANS` | pax | 2 | no-tiny-font (8) |
| `setup=OBJECTIVES` | pax | 2 | no-tiny-font (8) |
| `setup=SECRETS` | pax | 2 | no-tiny-font (8) |
| `status=COMPLETE` | pax | 2 | enabled-action (4) |
| `status=REDISTRIBUTE` | pax | 2 | no-tiny-font (4) |
| `status=SCORE_OBJECTIVES` | pax | 2 | no-tiny-font (3), not-covered (1) |
| `tacticalStep=PRODUCTION` | pax | 2 | no-tiny-font (4) |


## Decision kinds no snapshot reached

The sweep's own catalogue (`shots/catalogue.json`, mirroring `WINDOW_SURFACES` in
`tests/engine/fuzz.py`, the `src/core/game_state.py` enums and the offer branches of
`domains/offers/OffersModal.tsx`):

| Discriminator | Seen | Never reached |
|---|---|---|
| `WINDOW_SURFACES` (16) | all 16 | — |
| `setup` (SetupStage) | SECRETS, CUSTODIANS, OBJECTIVES | — |
| `pendingWindow` (WindowType) | all 7 | — |
| `activeCombat` (kind.step) | space.AFB/ROLL/RETREAT/DONE, ground.ROLL/DONE | `ground.AFB`, `ground.RETREAT` — space-only in the rules, so not a gap |
| `activeInvasion` (InvasionPhase) | all 5 | — |
| `agendaPhase` (AgendaStep) | all 6 | — |
| `status` (StatusStep) | all 3 | — |
| `pendingOffers` (offer class) | generic, research, hyperlane | **`deal`**, **`pools`** — the deal subtitle and the token-pool layout never appeared in any snapshot |
| `thundersEdge` | ingress, placement | — (the flows could not build this board; official/pax reached both) |
| `phase` | strategy | — |
| `reactionPause` (event.moment) | 6 kinds: `agenda.revealed.after`, `combat.won.after`, `economy.commodities_replenished.when`, `phase.end`, `strategy.action.when`, `unit.sustain_damage.after` | — (open set: every card timing) |
| `pendingStrategy` (primary step) | 18 steps | open set (card-specific steps) |

Real gaps to chase for a 100 % sweep: **`pendingOffers=deal`** and **`pendingOffers=pools`**.

## Limits of this sweep

- **Seat:** the backend is a local host, so all seats' windows are visible and the index `seat` is
  metadata. The "deciding" wording inside a banner depends on the desk player (the active-turn
  player), which is not necessarily the seat the index names; the windows themselves are the same.
- **Test clock:** saves written during a reaction pause or a held play carry `opened_at = 1_000_000`
  (the flow harness pins the clock). The banner counts down locally from mount, so the shot shows it
  open; on this server the window is long expired by wall clock, so any POST would release it at
  once. No request was sent, so all of them stayed open for the shot.
- **Assets:** graphics/fonts are outside the repo; a 404 for an image is an environment artefact
  (finding 9), not a UI defect.
- **Not sampled:** the parity tests (`tests/engine/test_parity_*.py`) leave no snapshots (T-0258's
  note), so windows they alone reach are not in this sweep.
- **CPU:** the sweep ran with one worker while a 6-job arena run was in progress; timings above are
  under that load.

## Files

- `scripts/e2e_server.py` — `--seed-saves DIR` seeds only the saves the indexes name (the whole fuzz
  folder is thousands of files, and `POST /saves/load` lists the saves directory, ~10 s per load),
  and removes the temporary directory on exit.
- `frontend/e2e/audit/playwright.audit.config.ts` — the sweep's own config (same servers as
  `npm run e2e`, one worker, backend seeded).
- `frontend/e2e/audit/windows.audit.ts` — one test per saved game, the checks, the sidecars and
  `catalogue.json`.
- `frontend/e2e/audit/gallery.mjs` — `shots/index.html`.
- `frontend/package.json` — `e2e:windows`.
- `docs/audit/2026-12-09/WINDOWS.md` — this report.
- Artefacts (git-ignored): `fuzz_reports/windows/shots/` — 928 PNGs, 928 sidecars,
  `index.html`, `catalogue.json`.
