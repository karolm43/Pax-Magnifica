---
id: T-0117
title: PAX leader unlocks plus 11 PAX leaders (L1Z1X, Sol, Yin, Letnev, Arborec, Xxcha)
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game Black Spectrum commanders and heroes unlock on their PAX conditions and these 11 leaders work by
their PAX text, offers popping up for the player and the bot, while an official game is unchanged: L1Z1X agent
I48S and commander 2RAM, Sol agent Evelyn DeLouis and commander Claire Gibson, Yin hero Dannel of the Tenth,
Letnev agent Viscount Unlenn, commander Rear Admiral Farran and hero Darktalon Treilla, Arborec commander Dirzuga
Rophal, Xxcha agent Ggrocuto Rinn and commander Elder Qanoj.

## Context

- Cards: bsp_l1z1xagent, bsp_l1z1xcommander, bsp_solagent, bsp_solcommander, bsp_yinhero, bsp_letnevagent,
  bsp_letnevcommander, bsp_letnevhero, bsp_arboreccommander, bsp_xxchaagent, bsp_xxchacommander. Text
  `assets/data/leaders/black_spectrum.json` vs `pok.json`.
- **Shared mechanic first — unlocks (blocks every PAX commander and hero today):** `leaders.unlock_predicate`
  (`src/core/leaders.py:161-186`) returns `None` for a replaced leader before the `_BY_CONDITION` lookup;
  `has_event_unlock` (~189-214) needs a `variant=` hook; `claim_unlock` refuses (~287-291). Verified: every BSP
  commander/hero reports no predicate and no event. Plumbing exists: `register_unlock(id, variant=...)`
  (`leaders.py:57-83`), `on_event(..., variant=...)` (`rules_hooks.py:715-729`), tested in
  `tests/test_pax_gate_leaders.py:181-240`. Orchestrator decision: for a PAX leader, `unlock_predicate` falls back to
  the `_BY_CONDITION` lookup of the **PAX** printed condition (data-driven, so no official logic runs under PAX
  text); explicit `variant=` predicates keyed by the official id only where the condition is new: L1Z1X
  (dreadnoughts in 4 systems), Muaat (2 war suns on the board — state predicate, not the produce event), Creuss
  (non-delta wormholes). Muaat and Creuss predicates are built here; their abilities are T-0118. All 5 BSP heroes
  ("Have 3 scored objectives") unlock through the fallback. Rewrite the inert-state tests
  (`test_pax_gate_leaders.py:246-290,316-324`) to the new behaviour; keep one test that an uncoded PAX leader's
  ability stays inert.
- Rules to fix first: `docs/rules/R67.md:152-154` (§67.6 says PAX keeps the official commander effect and unlock —
  contradicts §67.8 point 7 and `R_leaders.md:22`; the PAX commander unlocks on its PAX printed condition and has its
  PAX effect); `R67.md:141-144` (PAX Alliance gives the PAX commander's effect once the commander is coded);
  `docs/rules/R61.md:11` (needs the PAX exception: an uncoded PAX leader is not manually claimable). The 10
  `bsp_*_alliance` notes are reminders of the commander text (`R67.md:145-151`) — no own effect.
- Rulings report (2026-12-05), reuse per card (`src/core/hooks/factions/`): l1z1xcommander `l1z1x.py:464` +
  dreadnought +1 die / +1 roll (`POINT_COMBAT_EXTRA_DICE`, `POINT_COMBAT_ROLL_MODIFIER`, `rules_hooks.py:41,43`);
  solcommander `sol.py:341-349`; yinhero `yin.py:736,752-800`; letnevhero `letnev.py:493-500`; arboreccommander
  `arborec.py:456-467`; xxchacommander `xxcha.py:513-530` + `core/coexistence.py`; solagent `sol.py:291-295` ("this
  combat"); xxchaagent `xxcha.py:455-477`; l1z1xagent — official `l1z1x.py:363` is the wrong event, new trigger
  after BOMBARDMENT destroys ground forces; letnevcommander `letnev.py:478-487` (TG pool on the card); letnevagent
  `letnev.py:423-428`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's fallbacks: arboreccommander "reduced cost of 1" = cost becomes 1 and must be paid
  (`F_arborec.md:52,54`); l1z1xcommander "number of planets in the active system" = all planets (literal);
  yinhero excludes legendary planets — the PAX text deliberately differs from `F_yin.md:114`, code it literally and
  record. A card with no reasonable analogue stays `text-only`.
- Kit `tests/pax_kit.py`; Activity; flow scenarios `tests/factions/test_flows_<faction>.py` (guard
  `test_flow_coverage.py`); the Alliance case: a PAX commander's effect reaches the Alliance holder.

## Steps

1. R67 / R61 fixes.
2. `src/core/leaders.py` — PAX unlock fallback + the three new predicates; tests.
3. Faction hooks — PAX registrations for the 11 leaders.
4. `tests/test_pax_leaders_a.py` (new) — unlock tests (PAX and official) + one `PaxCardCase` per leader; flows.

## Done when

- The 11 leaders `coded`; every PAX commander/hero has a working unlock (including the T-0118 factions); official
  leader tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_gate_leaders.py tests/test_leaders.py tests/factions -k "l1z1x or sol or yin or letnev or arborec or xxcha" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes: the technology lane may be editing the same faction files. Commit only this ticket's files, not
`docs/PAX_COVERAGE.md`; if a file you changed also holds another lane's uncommitted hunks, leave that file
uncommitted and list it in `## Result`. Never push.

## Out of scope

- T-0118 leaders' abilities, faction techs, mechs, frontend.

## Decisions for review

- **Unlocks (shared mechanic).** `leaders.unlock_predicate` now falls back to the condition-text table for a
  replaced leader, so the PAX printed condition decides and the official id-keyed predicate never runs under PAX
  text. Same-text commander conditions (Sol, Letnev, Arborec, Xxcha, Mentak, Winnu, Argent) are also registered
  by condition text; changed conditions get `register_unlock(..., variant="black_spectrum")`: L1Z1X "dreadnoughts
  in 4 systems", Muaat "2 war suns on the board" (state), Creuss "non-delta wormholes".
- **l1z1xcommander (2RAM).** "Game effects cannot prevent you from using BOMBARDMENT" is a new central point
  `bombardment.prevention_immune`, read by `invasion_bombard.bombard_targets` (law trait bans) and
  `bombard_groups` (Entropic Scar / Quietus). The chosen dreadnought's +1 die is `combat.bonus_dice` (one die for
  the group) and +1 result is `combat.single_unit_bonus` (the first undamaged unit of the type) - identical
  dreadnoughts make the "choose 1" a type choice.
- **l1z1xagent (I48S).** Removal is two infantry from ONE area (space or a planet); splitting 2 infantry between
  areas is not offered. The second decision belongs to the bombarding player (same two-step shape as the official
  agent).
- **solcommander (Claire Gibson) - `partial`.** The transport clause uses a pickup-only point
  (`movement.transport_own_cc`): a ship may pick up infantry in a system with the player's own command token but
  still cannot START its move there (Dominus Orb keeps the broader point). The extra transaction is granted at
  combat start when the player is the defender (any kind of combat). "Land infantry on your planets along their
  movement path" has no engine path yet and is declared `partial` rather than guessed.
- **yinhero (Dannel PAX).** Legendary planets are excluded literally (the PAX text differs from `F_yin`); the
  "other players cannot play action cards during this action" clause is a global effect (owner `None`) on
  `action_cards.forbidden`.
- **xxchaagent (Ggrocuto PAX).** "Ready any planet" needs a controlled planet; the optional removal targets a
  ground force on a planet of a system adjacent to the chosen planet (all system adjacency, matching F_xxcha).
- **xxchacommander (Elder Qanoj PAX).** `exhaust.ready_planets` now fires `COMPONENT_READIED/AFTER` for planets in
  the action phase. The coexistence move is limited to ground forces (infantry/mech - units that can coexist);
  structures are not moved.
- **letnevagent (Viscount PAX).** The post-round trade goods use the combat log's per-type hits of the chosen
  owner; the count is that owner's ships of the type in the active system. Non-fighter only.
- **letnevcommander (Farran PAX).** Trade goods sit on an effect (`leaders:letnevcommander:pax_pool`, scope
  combat); each SUSTAIN DAMAGE moves 1 out; the rest expire with the combat.
- **letnevhero (Darktalon PAX).** The round-end hook grants 2 command tokens (pool choice), purges the card and
  grants 1 trade good per ship that will be over the fleet pool once the unlimited effect is gone. The generic
  component-action cost may purge the card immediately (the official card has the same tension); the round-end
  purge is idempotent.
- **arboreccommander (Dirzuga PAX).** `ProductionGrant.cost_override` makes the order's total 1 and the player
  still pays it (F_arborec 52, 54).
- **Night lanes.** `docs/PAX_COVERAGE.md` was regenerated but not committed. `tests/test_pax_literal_guard.py`
  has another lane's uncommitted allowlist hunks (T-0112/T-0114/T-0116) and stays uncommitted; our entries are in
  it. `tests/factions/test_flows_mahact.py` is another lane's file and stays uncommitted.

## Result

- Changed: `src/core/leaders.py` (PAX unlock fallback), `rules_hooks.py` (bombardment prevention point +
  transport-own-CC point), `invasion_bombard.py`, `movement.py`, `production.py` + `game_state.py`
  (`ProductionGrant.cost_override`), `exhaust.py` (planet readied event), faction hooks `l1z1x`, `sol`, `yin`,
  `letnev`, `arborec`, `xxcha`, plus unlock conditions in `ghost`, `muaat`, `mentak`, `winnu`, `argent`;
  `docs/rules/R61.md`, `docs/rules/R67.md`.
- Tests: new `tests/test_pax_leaders_a.py` (11 `PaxCardCase`s + unlock tests), rewritten gate tests, PAX flow
  scenarios in the six `test_flows_<faction>.py`, `test_pax_catalogue_guard.py` condition-text rule.
- QA run in this session: batch command `421 passed`; full non-engine `8204 passed, 1 failed, 112 skipped` - the
  one failure is `tests/test_settle_label_classification.py` (`reaction_settings.py`, another lane);
  `uv run ruff check src tests` clean; `uv run mypy src tests` clean; `tests/test_central_points.py` 5 passed;
  `uv run python -m src.audit.pax_coverage --write` ran (report not committed).
- Open: Claire Gibson's landing clause (`partial`); T-0118 abilities still inert until its ticket.

### Review fixes

- **Self-contained commit:** own hunks only. `tests/test_pax_literal_guard.py` needed no new hunk
  (its T-0117 entries were already in HEAD); the remaining diff there is another lane's
  `agendas_pax_1` block and stays uncommitted. `src/core/exhaust.py` was staged through a filtered
  hunk so the foreign `ready_technology` change (T-0111) stays out.
- **R entries:** added `R61.md` §61.8 with the unlock rule and all eleven PAX leader effects.
- **Planet-readied contract:** `exhaust.ready_planets` now fires `COMPONENT_READIED/WHEN` with the
  same `component = planets` / `phase` fields as `agenda_phase._ready_all_planets`; Qanoj listens
  at `WHEN`.
- **Claire transport:** a new `movement.transport_own_cc` point is read only in the pickup check;
  only **infantry** is exempt, and the hook's source is the commander owner (Alliance included).
  Ship movement out of an own-command-token system stays forbidden.
- **Command-token choice helper:** `command_tokens.pool_choice_options` /
  `pool_choice_inputs` / `apply_pool_choice`; used by Letnev (Darktalon), Custodian's Favour and
  Operation Archon. `agendas_pax_1` keeps its own copy (T-0123 still open) - noted, not edited.
- **Darktalon trade goods:** paid only in the `FLEET_POOL` window for ships actually removed, via
  the `leaders:letnevhero:pax_refund` marker after the 2 command tokens are placed.
- **Viscount scope:** the round-end hook reads only `leaders:letnevagent:pax_track` owned by the
  agent's player; the extra die uses the chosen owner's `pax_die` effect.
- **Flows:** Dirzuga now produces a cruiser and pays the reduced cost (1 TG); Xxcha has a Qanoj vote
  test (planet influence +1) and a readied-planet coexistence move through the PAX agent; existing
  Viscount/Darktalon options are accepted.
- **Ggrocuto:** only the player's own exhausted planets, then a ground force in an adjacent system.
- **I48S:** offered with no reinforcement token; the token is then taken from a chosen pool
  (`R_command_tokens`), or omitted when no pool has one.
- **PAX unlock fallback:** checks `entry_active` for the replaced source; docstring updated.
- **2RAM:** the champion format gives the extra die the same +1 (champion hits-on reduced by 1).
- **Yin hero:** blockers stop the offer when there is no legal non-home/non-legendary target;
  inputs are empty instead of one placeholder choice.
- **Creuss test:** a delta-only state fails the PAX predicate; three gamma **token** wormholes
  pass. `xxcha.neighbors` is monkeypatched only for the Xxcha cases.
- QA after fixes: batch command **422 passed**; `tests/factions/test_flow_coverage.py` **3 passed**;
  full non-engine **8270 passed, 1 failed, 112 skipped** - the one failure is
  `test_settle_label_classification` (`reaction_settings.py`, another lane); `ruff` clean;
  `mypy src tests` shows only `tests/test_pax_agendas_1.py` (T-0123). `tests/test_pax_literal_guard.py`
  passes for the T-0117 entries; its remaining failure/allowlist diff is T-0123's uncommitted code.
