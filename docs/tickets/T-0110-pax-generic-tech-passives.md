---
id: T-0110
title: Code 10 PAX generic technologies (passive modifiers and combat windows)
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game these Black Spectrum technologies work by their PAX text — modifiers apply automatically, exhaust
abilities pop up as offers at the right moment — while an official game keeps the official technologies exactly
as today: Antimass Deflectors, Graviton Laser System, Plasma Scoring, Neural Motivator, Magen Defense Grid,
Sarween Tools, Duranium Armor, Assault Cannon, Gravity Drive, Transit Diodes.

## Context

- Cards: bsp_amd, bsp_gls, bsp_ps, bsp_nm, bsp_md, bsp_st, bsp_da, bsp_asc, bsp_gd, bsp_td. Text:
  `assets/data/technologies/black_spectrum.json` vs `assets/data/technologies/pok.json` (official).
- Baseline: `assets/config/pax.json` `"inherit_official": {}` and `tech_effects._VARIANT_CONTEXTS = {}` — every
  official hook/effect/window is OFF in PAX until registered. Registration API: `register_effect` / `on_event` /
  `register(..., variant=)` (`src/core/rules_hooks.py` ~729, ~763-777); every card also needs
  `tech_effects.register_contexts(alias, ..., variant="black_spectrum")` (`src/core/tech_effects.py` ~81-88) or no
  window shows (R67 §67.8 points 3 and 7). Where the PAX text keeps an official clause, reuse the official
  implementation through the variant registration — do not copy logic.
- Rules: `docs/rules/R67.md` §67.8; `docs/rules/R55.md`, `R57.md`, `R38.md`. Rulings: `docs/rules_tirules/C_technology.md`
  and its R_* links; `F_argent.md:44-48` (Plasma Scoring PAX text = Trrakan Aun Zulok's text, same engine path
  `hooks/factions/argent.py:465`, `extra_dice.py`).
- Rulings report (2026-12-05), official code to reuse: amd `hooks/technologies.py:59,72`, `rules_hooks.py:41` (+ new:
  after the opponent retreats... per PAX text); asc `technologies_combat.py:236,270` (+ exhaust: one unit type rolls
  twice this round); da `technologies_combat.py:170,194,209` (PAX: optional, pay 1 resource); gls `space_cannon.py:56`,
  `rules_hooks.py:86` (+1 each die; PLANETARY SHIELD units gain SUSTAIN); gd `technologies_combat.py:106` (+exhaust,
  ready for 1 resource after an anomaly move); md `technologies_combat.py:359,394` (rewritten); ps
  `technologies.py:148,161`; st `technologies.py:177` (+2nd exhaust clause, 1 per home-system dock); td
  `technologies_actions.py:438,503` (+ ground-combat-round window); nm `technologies.py:119`, `hand_limit.py:34`
  (+2 hand limit).
- Class C combos (T-0107): `hooks/factions/l1z1x.py:481` and `hooks/factions/argent.py:521` read the literal
  `"amd"` — PAX Antimass with Helmsman / Helix Protocol must be gated and tested here.
- Stale R text to fix here: `docs/rules/R55.md:24` (Magen ΩΩ vs `C_technology.md:127`), `R55.md:27`
  (Psychoarchaeology TG clause is implemented, `R57.md:9`), `R38.md:66` (Plasma Scoring is implemented,
  `R55.md:11`), `R57.md:15` vs `:23` (Predictive Intelligence self-contradiction).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling of the official card,
  record in `## Decisions for review`. Decided:
  - amd: retreat exists only in space combat (user, 2026-12-05) — the penalty applies to space combat rolls only.
  - gls: the official ruling (no effect in Space Cannon Defense) applies to the PAX +1 too.
  - ps: same rulings as Trrakan Aun Zulok (`F_argent.md:44-48`) — combat rolls excluded.
  - md: "action cards" = any opponent action card that would damage or destroy a war sun.
  - st: "home systems" = the existing per-player home helper (`board_graph.home_positions_by_player`); T-0113 later
    adds Space Dock II "treated as home".
- Kit: `tests/pax_kit.py`, recipe `docs/WARIANTY.md` "Testing a PAX card"; guard `tests/test_pax_literal_guard.py`.
  Every player-usable window needs an Activity entry (`core/activity.py`, `tests/test_activity.py`) and must pop up
  for the player (offer) and for the bot (same offers).

## Steps

1. `src/core/hooks/technologies*.py` (and `space_cannon.py`, `extra_dice.py` only where needed) — PAX registrations
   per card; official clauses reused via `variant=`.
2. `src/core/tech_effects.py` — PAX contexts for the 10 cards.
3. `tests/test_pax_tech_generic_a.py` (new) — one `PaxCardCase` per card; plus the two Antimass Class C combo tests.
4. Guard tables and the R fixes above.

## Done when

- The 10 cards are `coded` after `uv run python -m src.audit.pax_coverage --write`; each has a passing `PaxCardCase`.
- Official technology tests unchanged and green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/rulings_general/test_rulings_technology.py tests/test_technologies_combat.py tests/test_technologies_general.py tests/test_technologies_actions.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes: the objectives lane (T-0108/T-0109) may run at the same time; a failure in its files is not yours.
Commit only this ticket's files, not `docs/PAX_COVERAGE.md`; `tests/test_pax_literal_guard.py` only if its diff is
only yours. Never push.

## Out of scope

- Psychoarchaeology, Predictive Intelligence, Scanlink, Dacxive, Sling Relay, Integrated Economy, Fleet Logistics,
  X-89, Hyper Metabolism (T-0111); Self-Assembly (T-0112); unit upgrades (T-0113); faction techs; frontend.

## Decisions for review

- **amd (retreat penalty).** Applied to space combat rolls only (ticket decision). It is a
  `Duration.COMBAT_ROUND` effect owned by the OPPONENT and read through
  `POINT_COMBAT_ROLL_MODIFIER`, so it never touches the retreater's own rolls.
- **gls (ruling + second clause).** The official ruling "no effect in Space Cannon Defense" also
  covers the PAX +1: the +1 and the non-fighter assignment run only in `space_cannon.fire_offense`
  (Space Cannon Offense). The second clause ("your units with PLANETARY SHIELD gain SUSTAIN DAMAGE
  and may use it to cancel hits produced against your units in the same system") is **not
  automated**: the battle model has no hit slot for structures (PDS/space dock), so the card is
  declared `partial` (`rules_hooks.declare_partial`) and never reported as `coded` (T-0110
  follow-up).
- **ps.** Same rulings as Trrakan Aun Zulok (F_argent 44-48): AFB / Space Cannon / Bombardment
  only, combat rolls excluded; the player picks the unit (existing `extra_dice` source flow).
  Tests roll the AFB, Space Cannon and Bombardment dice for real.
- **md.** "Action cards" is implemented for **Direct Hit** - the only opponent action card in the
  engine that destroys a ship (including a war sun). A future card that damages a war sun must
  register the same `combat.direct_hit_immune` point. The ground-combat clause produces one hit
  per PLANETARY SHIELD unit on the planet (not per structure); after review the hits are
  **untyped** and assigned by the hit owner in the normal ASSIGN step - one `hit_targets` entry
  cannot name several different specific units, and N typed hits made an impossible plan with
  two shields.
- **st.** The shared "-1 on the first order" clause is re-registered through the official
  function. The second clause ("exhaust to reduce by 1 per space dock on a planet in home
  systems") is automated as `exhaust_sarween` in `/tactical/produce` (toggle in the production
  window, same plumbing as `exhaust_aida`); it fires only when a home-system space dock is using
  PRODUCTION and discounts once per dock on a planet in a home system
  (`board_graph.home_positions_by_player`).
- **td.** "1 planet you control that contains a structure" is any controlled planet whose units
  include a `UnitDef.is_structure` unit; the planet the combat is on is excluded, so the offer is
  never shown without a legal answer. "All your ground forces in that combat" = infantry/mech on
  the combat planet; they are transferred before the round dice.
- **gd.** Using the +1 exhausts the card (`SHIPS_MOVED AFTER` + `gravity_drive_used`). The
  recharge offer checks a gravity rift / supernova / wormhole on the start, route or destination
  system (not asteroid fields - the PAX text names only those three) and requires that the +1 was
  used in this tactical action (`state.gravity_drive_used`); a move through an anomaly with an
  already-exhausted card that never spent the bonus does not offer the recharge.
- **Class C combos (Antimass with Helmsman / Helix Protocol).** No code gate was added: the PAX
  text keeps the asteroid clause, the technology keeps its official id, and the existing reads
  are pure ownership reads (correct for both versions). Two tests prove the PAX technology still
  unlocks the asteroid destination.
- **Hook points added outside the listed files:** `space_cannon.shooter_modifier` (Magen +1 to
  the owner's rolls; the existing point is asked of the TARGET) and `combat.direct_hit_immune`
  (Magen war-sun protection). Both need one call in `core/space_cannon.py` /
  `core/hooks/reactions_combat.py`; no official registration exists, so official games are
  unchanged.
- **PAX source id.** `variants.BLACK_SPECTRUM` is the one constant for the Black Spectrum source;
  `space_cannon._gls_pax` reads the source from `registry.variant_replaced` (no hardcoded source
  string).
- **Partial status.** `rules_hooks.declare_partial(component_key, reason)` records a card with a
  not-automated clause; `variants.pax_component_status` returns `partial` before `coded`, the
  coverage report uses it, and `PaxCardMark` renders it like `text-only`. The shared PAX test kit
  accepts `partial=True` for such a case.
- **Shared payment.** `payment.payment_inputs` / `payment.can_pay` / `payment.pay_cost` are the
  one fixed-cost payment form + validation, used by both Firmament and the PAX Duranium / Gravity
  Drive offers (the copied helpers are gone).
- **Activity feed.** The two missing facts are now produced centrally: `repaired` (undamaged
  count grew; destroyed damaged units do not count) and `tech_exhausted`. Duranium / Assault
  Cannon / Transit Diodes / Gravity Drive therefore leave a visible feed entry, rendered by
  `describeActivity.tsx`.

## Result

### Changed files

- `src/core/hooks/technologies_pax.py` (new) - the ten PAX registrations: amd (asteroid/space
  cannon reuse + retreat penalty), gls (declaration; the roll path is in `space_cannon`), ps
  (SC/Bombardment/AFB extra die), nm (status draw reuse + hand limit +2), md (shooter +1, war-sun
  Direct Hit immunity, one hit per PLANETARY SHIELD unit), st (production discount reuse), da
  (optional repair, 1 resource if SUSTAIN DAMAGE was used), asc (start-of-combat reuse + exhaust
  to double one type's dice), gd (exhaust on use + ready for 1 resource after an anomaly), td
  (first clause reuse + leave-ground-combat clause); PAX `TechContexts` for all ten.
- `src/core/hooks/__init__.py` - import the new module.
- `src/core/space_cannon.py` - PAX GLS: exhaust available, +1 per die in Space Cannon Offense,
  the same non-fighter assignment rule; new shooter-side `space_cannon.shooter_modifier` term.
- `src/core/rules_hooks.py` - two hook points: `space_cannon.shooter_modifier`,
  `combat.direct_hit_immune`.
- `src/core/hooks/reactions_combat.py` - `_direct_hit_immune` asks the new PERMIT point (PAX
  Magen protects war suns; no official hook exists).
- `tests/test_pax_tech_generic_a.py` (new) - 10 parametrised `PaxCardCase`s, 6 clause tests
  (Magen hits, Magen war sun, Duranium free/paid, Assault Cannon start of combat, Gravity Drive
  recharge) and 2 Class C combo tests (Helmsman, Helix Protocol).
- `tests/test_pax_gate_exploration_tech.py` - updated to the new PAX GLS reality (coded +1 path,
  offline only without the exhaust; PAX windows now show).
- `tests/test_pax_catalogue_guard.py` - `space_cannon.gls` probe asks the OFFICIAL version; the
  official GLS declaration no longer counts for PAX (the PAX declaration does).
- `tests/test_pax_literal_guard.py` - the new module's replaced-id occurrences and the new
  `_gls_pax` gate entry classified/counted.
- `docs/rules/R55.md` - removed the stale Magen ΩΩ "skips a structure in space" note; the
  Psychoarchaeology action is implemented.
- `docs/rules/R57.md` - Predictive Intelligence's second ability is covered (self-contradiction
  fixed).
- `docs/rules/R38.md` - Plasma Scoring is implemented (stale "not implemented" removed).
- `docs/PAX_COVERAGE.md` - regenerated by the audit; **not committed** (ticket says so).

### QA (run in this session)

- During the batch:
  `uv run pytest -q tests/test_pax_tech_generic_a.py tests/rulings_general/test_rulings_technology.py tests/test_technologies_combat.py tests/test_technologies_general.py tests/test_technologies_actions.py tests/test_pax_literal_guard.py`
  -> **149 passed**.
- PAX guards (earlier run, before the objectives lane touched the tree):
  `tests/test_pax_catalogue_guard.py tests/test_pax_literal_guard.py
  tests/test_pax_coverage.py tests/test_pax_kit.py tests/test_pax_content_set.py
  tests/test_pax_errata_inherit.py tests/test_pax_gate_*.py` -> **1265 passed**.
- Full suite once at the end: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  -> **7932 passed, 10 failed, 112 skipped**. Nine failures are the objectives lane's edited
  `src/core/objective_events.py` / `src/core/objective_progress.py`
  (`test_pax_gate_objectives.py` x3, `test_pax_coverage.py` x3, `test_pax_kit.py` x1,
  `test_pax_catalogue_guard.py::test_every_gate_caller_is_listed`,
  `test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count`); the tenth is
  `tests/test_settle_label_classification.py::test_every_literal_label_is_classified`
  (`src/api/routers/reaction_settings.py:54`). None touches a file of this ticket - all are the
  parallel objectives/client lane.
- `uv run ruff check src tests` -> **All checks passed**.
- `uv run mypy src tests` -> **1 error**, `src/core/objective_progress.py:1159`
  (`PlanetStats | None` union-attr) in the objectives lane's modified file (T-0108/T-0109); not
  touched here. `uv run mypy` on every changed file -> **Success, no issues**.
- `uv run python -m src.audit.pax_coverage --write` -> wrote the report; all ten aliases show
  `coded`.

### Skipped / not run

- `tests/engine/` (slow bot simulation) was excluded as the QA command allows; no engine file was
  changed.
- Frontend QA: out of scope (no frontend file changed).
- GLS PLANETARY SHIELD SUSTAIN clause and Sarween Tools' exhaust clause: not automated (see
  Decisions).

### Open questions

1. **GLS second clause** needs a hit-assignment model for structures (PDS/space dock) in a system
   before "PLANETARY SHIELD units gain SUSTAIN DAMAGE" can be enforced; which zone/pool should
   the sustain cancel from? Until then the card is declared `partial`, not `coded`.
2. **Magen "action cards"** currently means Direct Hit only. If another action card can damage a
   war sun later, it must consult `combat.direct_hit_immune`.
3. ~~Sarween Tools exhaust clause~~ - resolved in the follow-up (`exhaust_sarween`).
4. ~~Activity facts for repair/exhaust~~ - resolved in the follow-up (`repaired`,
   `tech_exhausted`).

### Follow-up (review round, 2026-12-05)

Findings 1-8 on top of `2b5f3c9`:

1. **HIGH Magen multi-hit.** The hits are now produced untyped and assigned by the hit owner in
   the normal ASSIGN step; the typed N-hits plan (one `hit_targets` entry, `damaged` only from the
   first) was impossible with two shields. Test starts a ground combat with two PDS and assigns
   both hits.
2. **Gravity Drive recharge.** The offer now requires `state.gravity_drive_used` (the +1 was
   used in this tactical action); a negative test covers an exhausted card that never spent the
   bonus.
3. **Duranium / payment.** The offer exists only when a free repair is possible or 1 resource is
   payable; the payment fields appear only when every repairable unit used SUSTAIN DAMAGE; a
   negative test covers an unaffordable paid repair. The fixed-cost payment form/validation moved
   to `payment.payment_inputs` / `payment.can_pay` / `payment.pay_cost` and Firmament uses it too.
4. **PAX rule entries.** R55.9 documents all ten cards, including the GLS "offense only" ruling
   and the partial clause.
5. **Effect-path tests.** Plasma Scoring rolls the AFB die and real Space Cannon and Bombardment
   dice; Magen checks the +1 on a real Space Cannon roll and the Direct Hit target filter.
6. **PAX source id.** `variants.BLACK_SPECTRUM` is the one constant; `space_cannon._gls_pax` reads
   the source from `registry.variant_replaced` and asks the gate.
7. **Structure set.** `technologies_pax` reuses `direct_move.GROUND_FORCES`; Transit Diodes
   targets a planet with a `UnitDef.is_structure` unit.
8. **Transit Diodes targets.** The combat planet is excluded, so the offer never appears without
   a legal answer; a test covers a combat planet with the only own structure.

Truthful status: `rules_hooks.declare_partial` + `variants.PAX_STATUS_PARTIAL`; the coverage
report and the PAX card mark treat GLS as `partial` (like `text-only` in the frontend). The kit
accepts `partial=True` for such a case.

QA (follow-up):

- Ticket batch + `tests/test_activity.py tests/test_pax_coverage.py` -> **239 passed, 1 failed**;
  the one failure is `tests/test_pax_literal_guard.py` reporting only the parallel action-card
  lane's unclassified `battle.py` / `reactions_agenda.py` / `reactions_invasion.py` literals, not
  this ticket's files.
- `uv run ruff check` on every changed Python file -> **All checks passed**. Full
  `uv run ruff check src tests` -> **1 foreign error** (`tests/test_pax_gate_plots.py:376`, the
  plots lane).
- `uv run mypy` on every changed Python file -> **Success, no issues**. Full `uv run mypy src
  tests` -> **3 foreign errors** in `src/core/hooks/factions/firmament_pax.py` (leaders lane).
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` -> clean; `npx vitest --run src/domains` ->
  **1323 passed**; `PaxCardMark.test.tsx` -> **6 passed**; `npx eslint` on the changed files ->
  clean.
- `uv run python -m src.audit.pax_coverage --write` -> `bsp_gls` = `partial`, the other nine
  `coded`.
- Full suite once: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` ->
  **8037 passed, 8 failed, 112 skipped**. The 8 failures are the concurrent action-card / plots
  lane: `test_pax_catalogue_guard::test_every_gate_caller_is_listed` (`src/core/battle.py`),
  `test_flow_coverage` x2, `test_ruling_coverage` x2, `test_settle_label_classification`,
  `test_no_hardcoded_data_guard`, and the foreign entries in `test_pax_literal_guard`. None is in
  a file of this ticket.



## Review findings on 0d3a9d5 (reviewer 2026-12-05) — fix after T-0113 lands (production.py shared)

1. HIGH: official game gets the PAX Sarween exhaust clause — `production.py:1076,1126,1241` have no variant check and
   `routers/production.py:196-201` shows the toggle in every content set. Gate it to PAX; official-registry test +
   API test of `POST /tactical/produce` with `exhaust_sarween`.
2. MEDIUM: Sarween toggle hidden during a standalone grant (`routers/production.py:197`) though the engine allows it
   (`production.py:1112`); align with R55 §55.4 and write it in R55.
3. MEDIUM: `declare_partial` (`rules_hooks.py:1171-1188`) is not variant-scoped; `variants.py:966` checks partial
   before `pax_registered`. Add `variant=` like the other `declare_*`.
4. MEDIUM: Sol / Letnev / Keleres still hand-build planet+TG payment forms (`sol.py:181-191`, `letnev.py:295-303`,
   `keleres.py:187-199`); `payment.py:150-153` re-implements `card_labels.planet_name`. Route them through
   `payment.payment_inputs`.
6. LOW: `repaired` facts flood the status phase (`activity.py:873-916`); skip bulk `repair_all` like bulk readying.
7. LOW: vitest for `tech_exhausted` / `repaired` in describeActivity; update `boardQueries.ts:663-669` doc.
8. LOW: `objective_progress.py:1703` `_PAX_BLACK_SPECTRUM` → `variants.BLACK_SPECTRUM`.

### Second review fixes (2026-12-05)

Items 1-4 and 6-8 on `0d3a9d5`:

1. **Sarween is PAX-only.** `production.sarween_pax(registry)` gates the second clause;
   `sarween_can_exhaust`/`sarween_discount` return false/0 in an official game, `order_cost` and
   `produce` raise `ValueError` for `exhaust_sarween=True`, and the production view reports
   `{"ready": false, "discount": 0}`. Tests: core official-registry rejection, API
   `POST /tactical/produce` 422 in an official game and 200 in PAX (the card is exhausted).
2. **Standalone grants.** The view offers the toggle when `grant is None or grant.standalone`
   (Construction / Warfare are regular dock PRODUCTION uses, R55 §55.4); the frontend toggle
   follows (`!grant || view.standalone`); a test covers a standalone `ProductionGrant`. R55.9
   states the rule.
3. **`declare_partial` is variant-scoped.** Key = `(variant, component_key)`; `partial_reason` /
   `is_partial` take `variant`; `pax_component_status` checks the source in
   `registry.variant_replaced`; `technologies_pax` passes `variant=PAX`. A test proves a partial
   declaration for another source does not make the PAX card partial.
4. **One payment form.** `payment.payment_inputs` now uses `card_labels.planet_name`, accepts
   `required` and `auto_trade_goods`, and Sol / Letnev / Keleres route their forms through it;
   their effects pay through `payment.pay_cost`. `tests/factions -k "sol or letnev or keleres or
   firmament"` -> **266 passed**.
6. **No status-phase repair flood.** `_repair_facts` skips the status phase (bulk `repair_all`
   is like bulk readying); a test asserts no `repaired` fact there.
7. **Frontend facts.** `describeActivity.techFacts.test.tsx` covers `repaired` (space and planet)
   and `tech_exhausted`; `boardQueries.ts` lists the two fact types.
8. **Source constant.** `objective_progress.py` uses `variants.BLACK_SPECTRUM`.

Visible PaxCases: GLS, Assault Cannon, Transit Diodes and Gravity Drive now run with
`visible=True` and assert the `tech_exhausted` Activity fact; the accepted Duranium repair test
asserts the `repaired` fact (the PaxCardCase itself keeps `visible=False` because it declines the
offer to show the PAX difference).

QA (second review):

- Ticket batch + `tests/test_activity.py tests/test_pax_coverage.py` -> **245 passed, 1 failed**
  (the literal guard reports only `agendas_pax.py`, the T-0122 lane).
- `tests/factions -k "sol or letnev or keleres or firmament"` -> **266 passed**.
- Frontend: `tsc` clean; `vitest src/domains` -> **1326 passed**; the new
  `describeActivity.techFacts.test.tsx` + `PaxCardMark.test.tsx` -> **9 passed**; eslint clean.
- Full non-engine suite -> **8111 passed, 6 failed, 112 skipped**. All 6 are foreign:
  `test_agenda_tally` x2, `test_central_points` (`agendas_pax.py` setattr),
  `test_pax_catalogue_guard::test_every_gate_caller_is_listed` (`agenda_tally.py`),
  `test_pax_literal_guard` (`agendas_pax.py` entries), `test_settle_label_classification`.
- Full `ruff` / `mypy`: only foreign errors (`agenda_tally.py`, `agendas_common.py`,
  `agendas_pax.py`, `test_agenda_tally.py`). Every changed file is clean.
- `pax_coverage --write`: `bsp_gls` = `partial`, the other nine `coded`.
