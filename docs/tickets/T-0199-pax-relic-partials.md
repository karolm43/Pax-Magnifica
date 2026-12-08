---
id: T-0199
title: PAX relic partials - Maw of Worlds "exhaust this instead", Lightrail Ordnance purge
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Maw of Worlds can be exhausted in place of a ready technology or legendary planet card, offered at that moment;
Lightrail Ordnance can be purged at any time to destroy a space dock as its card says.

## Context

- Rulings: `docs/rules_pax/C_relics.md` `## Maw of Worlds` (absol-faq: the other card must be ready and able to be
  exhausted; Maw is exhausted instead), `## Lightrail Ordnance`.
- Declared partials: `src/core/hooks/relics_pax_b.py:252-268` (Maw: no decision window),
  `:619-643` (Lightrail: no purge route).
- Maw needs one central hook where a technology / legendary planet card is exhausted (`src/core/exhaust.py`) -
  a substitution offer, never a per-card branch. Lane B, after T-0189 (T-0189 owns `exhaust.py` first).

## Steps

1. Central "exhaust a card" point asks a PERMIT/offer hook for a substitute; Maw answers when ready; the offer pops up
   for the owner with both choices.
2. Lightrail: a component action / "at any time" offer per its card, through the central purge (`relics.purge_relic`)
   and `unit_ops` destruction.
3. Remove both `declare_partial`; regenerate `docs/PAX_COVERAGE.md`.
4. Tests in `tests/test_pax_relics_b.py`; API flows in `tests/factions/test_flows_absol.py`; Activity lines.

## Done when

- Both cards `coded`; flows green.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/exhaust.py src/core/hooks/relics_pax_b.py
uv run mypy src/core/exhaust.py src/core/hooks/relics_pax_b.py
```

## Out of scope

- `frontend/**`; other relics.

## Result

Both cards are `coded`; the base game is unchanged.

### Changed files

- `src/core/exhaust.py` - ONE announcement point: `_announce_exhausted` fires `COMPONENT_EXHAUSTED/AFTER`
  (`{player, component, kind, card}`) whenever a technology or legendary planet card newly exhausts, plus
  `ready_substituted` (the card the substitute paid for stays ready; Valefar twin included). `announce=False`
  marks a card that merely ARRIVES exhausted.
- `src/core/hooks/relics_pax_b.py` - Maw's offer (`maw_substitute`, optional, variant-gated) and Lightrail's
  at-any-time ability (`declare_any_time` + blocker + inputs + `lightrail_purge`); both `declare_partial`
  removed.
- `src/core/relic_actions.py` - `declare_any_time` / `is_any_time` / `run_any_time_effect` (variant-gated like
  the agent flag); `form` fills inputs for an at-any-time relic and reports `any_time`.
- `src/api/routers/relics.py` - `POST /relic/use` (actor-guarded) for a declared at-any-time relic; no turn
  action. `src/api/schemas/cards.py` - `any_time` on the relic form.
- `src/core/control.py` - a legendary card captured with its planet is exhausted with `announce=False` (no
  "would exhaust", so Maw is not offered).
- `src/core/game_events.py` - `COMPONENT_EXHAUSTED` documentation (new emitter + ctx keys).
- `tests/test_pax_relics_b.py` - both kit cases now non-partial; 8 new tests (technology/legendary swap,
  decline, already-exhausted card, exhausted relic, captured card, Lightrail dock+ships, Plenary, blocker,
  form, official gating); `tests/factions/test_flows_absol.py` (append) - 3 API flows; `tests/test_activity.py`
  (append) - 2 feed tests; `tests/test_pax_literal_guard.py` - new literal counts classified.
- `docs/rules_pax/C_relics.md` - the two `## Implementation gaps` bullets removed; `docs/PAX_COVERAGE.md`
  regenerated (only my two rows + counts kept, other lanes' rows restored).

### QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py
213 passed
uv run ruff check src/core/exhaust.py src/core/hooks/relics_pax_b.py src/core/relic_actions.py src/core/control.py src/core/game_events.py src/api/routers/relics.py src/api/schemas/cards.py tests/test_pax_relics_b.py tests/test_pax_literal_guard.py tests/factions/test_flows_absol.py tests/test_activity.py
No issues found
uv run mypy src/core/exhaust.py src/core/hooks/relics_pax_b.py src/core/relic_actions.py src/core/control.py src/core/game_events.py src/api/routers/relics.py src/api/schemas/cards.py tests/test_pax_relics_b.py
Success: no issues found in 8 source files
```

Also green: `tests/test_game_events.py`, `tests/test_pax_literal_guard.py`, `tests/test_actor_guard.py`,
`tests/test_pax_coverage.py`, `tests/test_relics.py`, `tests/test_rules_content.py`,
`tests/test_ruling_coverage.py`, `tests/test_timing_emissions.py` (483 passed);
`tests/test_technologies_*.py`, `tests/test_technology.py`, `tests/test_command_tokens_exhaust.py`,
`tests/test_component_action.py`, `tests/factions/test_nomad.py`, `tests/factions/test_sardakk.py`
(284 passed); `tests/test_pax_relics_a.py`, `tests/test_pax_relic_immunity.py`,
`tests/test_pax_gate_notes_relics_agendas.py`, `tests/test_relic_forge.py` (102 passed).

### Anti-vacuity

Each production line was temporarily disabled, the named test run (failure line captured), then restored and
run green (`82 passed` for `tests/test_pax_relics_b.py`, `213 passed` for the ticket QA).

1. `exhaust.exhaust_technology` announcement removed - `tests/test_pax_relics_b.py:1533`
   `next(o for o in state.pending_offers ...)` -> `StopIteration`.
2. `exhaust.exhaust_legendary` announcement removed - `tests/test_pax_relics_b.py:1585`
   `maw = next(...)` -> `StopIteration`.
3. `control.py` `announce=False` removed - `tests/test_pax_relics_b.py:1611` `assert not state.pending_offers`
   -> `assert not [PendingOffer(id='of1', player_id='p2', ... 'Maw of Worl...')]`.
4. `exhaust.exhaust_relic(...)` in `maw_substitute` removed - `:1537`
   `assert 'mawofworlds' in state.players['p1'].exhausted_relics` -> `assert 'mawofworlds' in []`.
5. `exhaust.ready_substituted` call removed - `:1536`
   `assert 'amd' not in state.players['p1'].exhausted_technologies` -> `assert 'amd' not in ['amd']`.
6. `relics.purge_relic` in `lightrail_purge` removed - `:1643`
   `assert 'lightrailordnance' not in player.relics` -> `assert 'lightrailordnance' not in ['lightrailordnance']`.
7. dock `unit_ops.remove_units` removed - `:1645`
   `assert 'spacedock' not in ...planet_units[planet]['p1']` -> `assert 'spacedock' not in {'spacedock': 1, 'infantry': 2}`.
8. ship loop condition forced false - `:1647` `assert not state.systems['000'].space_units` ->
   `assert not {'p1': {'cruiser': 1, 'fighter': 2}, 'p2': {'destroyer': 1}}`.
9. `relic_actions.declare_any_time(...)` removed - `:1641` `assert implemented` -> `assert False`.
10. `POST /relic/use` is new code: without the route the API flow is a 404, so the flow tests cannot pass on
    the old path (no separate run needed).

`tests/factions/test_flows_absol.py` also failed once mid-session on
`test_arms_reduction_against_places_ships_without_research` (another lane's new PAX agenda test, its
`agendas_pax_1._unit_upgrades` filtering); the same command is green now and the test also passes with every
T-0199 file reverted to HEAD, so it was a transient parallel-edit state, not this ticket.

### UI for the designer

- **Lightrail Ordnance** stays `kind: "passive"` but the form now returns `any_time: true` and `inputs`
  (`{"key": "dock", "options": [{value: "<position>|<zone>|<base type>", label: "SPACEDOCK - <system>"}]}`).
  A driver in the Relics tab: "Use at any time" -> dock picker -> `POST /relic/use`
  `{player_id, relic_id, actor_id, params:{dock}}`. The card leaves the tab (purged) and the feed shows
  `relic lost` + `units` losses.
- **Maw of Worlds** needs no new component: it is a normal optional offer (`/offers`, name "Maw of Worlds",
  label "Maw of Worlds: exhaust this card instead", Accept/Decline, no inputs). Optional polish: the window
  names the relic only, not the card it replaces - if the designer wants "instead of <card>", the offer needs
  the exhausted card exposed in `offers_view` (backend change, not in this ticket).

### Skipped checks

- `frontend/**` (out of scope): no `tsc`/`eslint`/`vitest`; the Lightrail window is listed above.
- `tests/engine/**` / full suite: engine untouched, orchestrator owns the full gate. The bot does not yet
  enumerate `POST /relic/use` (no new `Action`), so it will not use Lightrail - engine follow-up, not this
  ticket.
- `uv run python -m src.audit.timing_catalog --write`: the `COMPONENT_EXHAUSTED` emitter list changed; the
  generated catalog file was not regenerated (out of lane, other lanes touch `docs/`).
- `uv run mypy tests/test_activity.py`: one pre-existing error at `:1482` (another lane's test), not my code.
- `uv run python -m src.audit.hook_coverage --write`: new PAX hooks change coverage counts; another lane
  already regenerated those docs in this working tree.

### Open questions

- None blocking. The "which card pays" pre-declaration question was avoided: `core/exhaust.py` pays the cost
  first and offers the swap immediately, so no state ever has an unpaid cost and the net result is the card's
  text (the card readies, Maw exhausts).

### Review round (2026-12-08)

Fixed every review point; status stays `review`.

1. **One emission per technology exhaust.** `faction_components.pay_cost` returns right after
   `exhaust.exhaust_technology` (the one emitter, `exhaust._announce_exhausted` with `kind`/`card`);
   leaders/breakthroughs keep their own event. New `tests/test_faction_components.py` counts the
   events for a technology and for a leader.
2. **Docs.** `docs/rules/R59.md` §59.10: Maw and Lightrail no longer say Partial (both name the
   route). `relics_pax_b.py` module docstring points at `docs/rules_pax/C_relics.md`
   `## Implementation gaps` instead of a non-existent ticket heading.
3. **Reports regenerated** from the whole tree: `uv run python -m src.audit.timing_catalog --write`
   (`docs/OKNA_CZASOWE.md`, one row: the new emitter) and
   `uv run python -m src.audit.hook_coverage --write` (`docs/POKRYCIE_HOOKOW.md` 695 -> 1129,
   `docs/pokrycie_hookow/hooki.md`). The jump also carries other lanes' in-flight hooks - the report
   was stale, as the review allowed.
5. **Lightrail kit case** no longer sets `same_in_both=True`; the kit's difference guard runs
   (official: relic + dock stay; PAX: purged).
6. **Passive assertion restored in both halves** (`rules_hooks.forbidden(POINT_SPACE_CANNON_GRANTED)
   == {"spacedock:5:2"}`). It is read on `run.before`: after the purge the relic source is gone, so
   asking the post state would be empty in PAX.
7. **Dock label** uses `fleet_pool.unit_name` ("Space Dock I", "Plenary Orbital"), never the raw
   base type; asserted in the form test.
8. **Distinct 422s.** `run_any_time_effect` raises `You do not have the relic <name>.` for the
   not-owned case; the router keeps `... has no 'at any time' ability in this game.` for the rest.
   Flow tests cover both messages.
9. **`form` consults `block_reason`**: a blocked at-any-time relic returns no inputs (no empty
   picker) and `relic_cards.playability` marks the row with `any_time: true`, `playable` only when
   the blocker and inputs allow it (`RelicPlayability.any_time` in the schema).
10. **`ready_substituted`** carries a `HOOK-CANDIDATE` note on why it bypasses `ready_cost`, and the
    Valefar twin branch is now tested (`test_ready_substituted_readies_the_valefar_twin`).
11. **Forged dock** (`001|<planet>|spacedock` of the opponent) is rejected; `_lightrail_act` no
    longer walks a one-element `next(...)`.
12. **`docs/rules_pax/C_relics.md`** "Maw of Worlds" records the pay-first/offer-after ordering as
    `[C]` with its consequence (the transient exhaustion is announced, not a second cost).

QA (this round):

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py
223 passed
uv run pytest -q tests/test_actor_guard.py tests/test_game_events.py tests/test_timing_emissions.py tests/test_relics.py tests/test_faction_components.py
414 passed
uv run pytest -q tests/test_pax_literal_guard.py tests/test_pax_coverage.py tests/test_relic_forge.py tests/test_pax_relic_immunity.py
75 passed
uv run ruff check src/core/faction_components.py src/core/relic_actions.py src/core/relic_cards.py src/core/hooks/relics_pax_b.py src/core/exhaust.py src/api/schemas/cards.py src/api/routers/relics.py tests/test_faction_components.py tests/test_pax_relics_b.py tests/factions/test_flows_absol.py
No issues found
uv run mypy src/core/faction_components.py src/core/relic_actions.py src/core/relic_cards.py src/core/hooks/relics_pax_b.py src/core/exhaust.py src/api/schemas/cards.py src/api/routers/relics.py tests/test_faction_components.py tests/test_pax_relics_b.py
Success: no issues found in 9 source files
```

Note: one run of the 4-file command hit `test_minister_policy_deals_the_status_phase_action_cards`
(lane A's in-flight `agendas_pax_2/3.py` + `status_phase.py`, mtime 01:33-01:39 during the run); the
same command was green immediately before and after, and the test passes alone and with its file.

### Anti-vacuity (review round)

New/changed production lines reverted one at a time, test run, failure captured, restored green.

1. `pay_cost` duplicate restored (`exhausted = True` instead of `return`) -
   `tests/test_faction_components.py::test_technology_pay_cost_emits_one_exhaustion`:
   `assert 2 == 1` with both contexts listed.
2. `form` ignores the blocker - `test_lightrail_form_has_no_picker_without_a_dock`:
   `assert [{'key': 'dock', ...}] == []`.
3. `playability` at-any-time branch removed - `test_lightrail_playability_row_offers_the_driver`:
   `assert False is True`.
4. `run_any_time_effect` not-owned branch removed - `test_lightrail_route_refuses_a_relic_the_player_does_not_have`:
   `'{"detail": "lightrailordnance has no \'at any time\' ability in this game."}'` does not contain
   `You do not have the relic Lightrail Ordnance`.
5. `fleet_pool.unit_name` label reverted to `base_type.upper()` - `test_lightrail_form_exposes_its_docks`:
   `assert 'Space Dock' in 'SPACEDOCK - Tiamat (...)'`.
6. `ready_substituted` single-card branch - `test_ready_substituted_readies_the_valefar_twin`:
   `assert ['amd'] == []`.
7. Lightrail variant grant returns `set()` - `test_each_card[lightrailordnance]` fails on the
   passive assertion in both halves.
8. Earlier lines re-proved after the review edits: the technology/legendary announcements
   (`test_maw_takes_the_exhaust_of_a_technology`, `..._legendary_planet_card`), the capture
   `announce=False`, Maw's relic exhaust/ready, and Lightrail's purge/dock/ships/declaration all
   fail when disabled. `same_in_both` was a kit guard, not production: removing it re-enables
   `_assert_different`, which now runs because the halves differ (official keeps the relic, PAX
   purges it).
