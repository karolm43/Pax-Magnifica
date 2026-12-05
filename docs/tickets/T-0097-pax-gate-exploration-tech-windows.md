---
id: T-0097
title: PAX gate covers exploration handlers, technology window table and the GLS core path
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game a replaced exploration card never resolves through an official handler (PAX DMZ does not run the
official "ground forces to space, structures removed" branch; the name-keyed instant handlers can never match a PAX
card, even after a rename), the technology indicator in the player panel never shows an official window or
"ready/exhausted" flag for a replaced technology, and the Graviton Laser System official assignment rule does not run
for the PAX card. An official game behaves exactly as today. No PAX effect is written; a replaced card without a PAX
registration is inert (R67 §67.8 point 7).

## Context

- Depends on T-0095 (`variants.official_active` / `entry_active`). Use them; no second gate.
- Source: `docs/rules/R67.md` §67.8 point 7; audit `docs/plans/pax-foundation-audit.md` §2 E1, T2, T3 and §6 F2/F5.
  Pure variant infrastructure — no rulings report (orchestrator step 1a exemption).
- Paths (audit file:line, re-check against the tree):
  - E1 `exploration._INSTANT_APPLY` keyed by card **name** (`src/core/exploration.py:609-619,961`), `card.resolution`
    branch (`:949-962`), DMZ attach special case keyed `attachment_id == "dmz"` (`:631-655,995`). The ongoing
    restriction `planet_stats.is_demilitarized` (`planet_stats.py:49-54`) is the same in both texts — keep it.
  - T3 `tech_effects.TECH_CONTEXTS` (`src/core/tech_effects.py:33-73`) shipped via `api/web_players.py:497`
    (22 replaced techs, e.g. `pa`, `pi`, `st`, `da`, `md`, `sar`, `gls`).
  - T2 `space_cannon.GLS` / `exhaust_gls` (`src/core/space_cannon.py:55,769-813,963`).
- Prefer keying the instant handlers by card **id** (gated `explores:<id>`) over name; if the data makes that
  impossible, gate by the id of the resolved card and add a test that a renamed PAX card still misses.

## Steps

1. `exploration.py` — instant handlers and the DMZ attach branch run only when the card's `explores:<id>` is
   official-active (or a variant registration exists).
2. `tech_effects.py` — `TECH_CONTEXTS` entries are skipped for replaced technologies (optional `variant=` support for a
   later PAX entry); `api/web_players.py` needs no change if `active_techs` already filters.
3. `space_cannon.py` — GLS behaviour only when `technologies:gls` is official-active.
4. New `tests/test_pax_gate_exploration_tech.py`: PAX ⇒ DMZ explore does not run the official branch, an instant
   handler cannot match a replaced card, `active_techs` omits a replaced tech, GLS rule off; official ⇒ unchanged.

## Done when

- PAX: no official exploration handler, tech window entry or GLS branch is reachable for a replaced id.
- Official: existing exploration / tech_effects / space cannon tests pass unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_gate_exploration_tech.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Leaders (T-0095), notes/relics/agendas/PI (T-0096), coverage + guard (T-0098), plots (T-0099), objectives (T-0100).
- Any PAX card effect. Frontend.

## Result

Status: implemented (review round 1 fixes included), QA green.

### Changed files

- `src/core/exploration.py` — instant handlers and the DMZ attach branch are gated by the card
  id (`explores:<id>`), never by the name alone. `_instant_handler(registry, card)` is the one
  lookup used by options, resolution and the DMZ branch: it picks the version in play with
  `variants.entry_active`; when the card is inherited (`inherit_official`) the official entry
  runs first and the variant registration runs as its delta (`_chain_apply`). A replaced card
  with no PAX registration resolves **inert**, not "by hand": `options_for` offers a single
  `inert` option and `resolve` returns "No effect - this PAX card is inert until its PAX stage
  ticket." (the card is still discarded, so the game cannot stall). `register_instant(...,
  variant=)` keeps official and PAX registrations in separate tables and rejects options
  without an apply handler. `_apply_attach` and the DMZ capacity check run the official
  "ground forces to orbit, structures removed" branch only when the official version is in
  play (`_official_card`). `card.id` is the official id under the PAX overlay (`merge` keeps
  identity), so the data-driven Dyson Sphere/Paradise World/Tomb attach and
  `planet_stats.is_demilitarized` are untouched.
- `src/core/tech_effects.py` — `active_techs` asks `_contexts_for(registry, alias)`, which picks
  the version in play with `variants.entry_active`; a replaced technology with no PAX entry
  shows no official window and no ready/exhausted flag. With `inherit_official` the official
  windows stay and the variant contexts are appended (official first). `register_contexts(...,
  variant=)` is the PAX entry point (`_VARIANT_CONTEXTS`). `api/web_players.py` needed no
  change: it ships the already filtered `active_techs`.
- `src/core/space_cannon.py` — `_gls_official(registry)` (explicit registry at every call site;
  `None` only in trusted-mode `assign_hits`, which falls back to `rules_hooks.bound_registry()`)
  and the new public `gls_exhaust_available(state, registry, player_id)` (gate + technology
  present + not exhausted). `fire_offense` refuses `exhaust_gls=True` with a 422 `ValueError`
  when `technologies:gls` is replaced; `assign_hits` ignores a `gls` flag in the window context
  in that case. Official game unchanged.
- `src/api/schemas/combat.py` + `src/api/routers/space_cannon.py` — `SpaceCannonSideHelp`
  gains `glsExhaustAvailable` (serialization alias), computed per side in `_build_panel` with
  `space_cannon.gls_exhaust_available(state, ctx.registry, player_id)`.
- `frontend/src/api/boardQueries.ts` — `SpaceCannonSide.glsExhaustAvailable`.
- `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.tsx` — the Graviton toggle
  and the `exhaust_gls` argument now come from the backend flag instead of the client's
  `techs`/`exhaustedTechs`; a PAX game therefore never offers the move that returned 422.
  Logic only, no styling change.
- `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.test.tsx` — new vitest case
  (2 tests, ARIA roles): the toggle is absent when the backend says the official exhaust is not
  available (PAX) and present when it is; the rest of the turn card still renders.
- `tests/test_pax_gate_exploration_tech.py` — new suite (16 tests): PAX DMZ keeps the units and
  attaches with no official effect (official clears them) and `is_demilitarized` still blocks
  placement/`deploy_planets`; a PAX instant card is inert (official shows "produce"); a renamed
  PAX card still misses the name-keyed official handler (gate by id); unreplaced PAX explores
  (`dv1`, `ed1`, `ms1`) keep their handlers; `register_instant(variant=...)` API and the
  options-without-apply rejection; inheritance runs the official handler first in exploration
  and merges tech windows; `active_techs` omits replaced technologies and shows a variant
  registration only in PAX; GLS rule off in PAX / unchanged officially; `assign_hits` ignores a
  stale official `gls` flag under PAX; the Space Cannon panel flag is `true` officially and
  `false` in PAX; every replaced instant exploration card without a registration is inert.

Decision recorded: id-keying the instant tables (the ticket's preferred option) would have
required editing `src/core/exploration_frontier.py` (20 registrations, outside this ticket's
files) and one handler serves many ids with one name (`frln1/2/3`). The ticket's fallback is
implemented: the gate key is the resolved card id, the name is only the handler-table key, with
the rename test it asks for. The `declare_data_driven("explores:dmz")` /
`declare_player_option("technologies:gls")` status issue stays in T-0098.

### QA

- `uv run pytest -q tests/test_pax_gate_exploration_tech.py` → **16 passed**.
- Neighbours (`tests/test_exploration.py`, `test_exploration_api.py`, `test_technologies_review.py`,
  `test_technologies_actions.py`, `test_space_cannon.py`, `test_pax_gate_leaders.py`,
  `rulings_general/test_rulings_technology.py`, `rulings_general/test_rulings_exploration.py`)
  → **201 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → **6538 passed, 112
  skipped**.
- `uv run ruff check src tests` → **All checks passed!** (a transient F401 in
  `src/core/agenda_riders.py` / `objective_progress.py` came from parallel builders mid-edit and
  was fixed by them; not touched here).
- `uv run mypy src tests` → **Success: no issues found in 743 source files**.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` → clean; `npx eslint` on the changed files →
  clean; `npx vitest --run src/domains/game-shell/components` → **59 files, 342 tests passed**.

Skipped: `tests/engine/` (bot simulation, untouched). The `declare_data_driven`/`declare_player_option`
status is T-0098 by instruction.

### Open questions

- None blocking. Stage work (PAX card effects P2-P7) registers PAX exploration handlers via
  `register_instant(..., variant=...)` and PAX tech windows via `register_contexts(...,
  variant=...)`; a PAX GLS variant registration does not exist yet, so the PAX GLS card is
  currently inert (R67 §67.8 point 7) and its panel toggle is not offered.
- Inherent to the name-keyed handler table: an `inherit_official` instant card whose PAX name
  differs from the official name has no official entry reachable under that name (the data has
  no inherited explore today). Tech windows are unaffected (they are keyed by alias).
