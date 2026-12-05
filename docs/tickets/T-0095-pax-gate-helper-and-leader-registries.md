---
id: T-0095
title: One PAX gate for non-hook code; leader unlocks and faction-component side registries obey it
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game no official leader logic runs under a PAX card: a replaced commander is never auto-unlocked by the
official condition (Ghost, L1Z1X, Muaat, …), official blockers / window uses / hold responses / cooperative pulls of a
replaced leader or technology are not offered, and the UI never calls a PAX card "available now" for an official
reason. An official game behaves exactly as today. This is foundation work: no PAX card gets an effect here — a replaced
card without a PAX registration is simply inert (R67 §67.8 point 7: no official logic under PAX text, no manual
fallback before PAX 1.0).

## Context

- Source of the rule: `docs/rules/R67.md` §67.8 point 7 and §67.6 "Known debt"; audit `docs/plans/pax-foundation-audit.md`
  §0, §2 L1-L3, §6 F1-F2. Pure variant infrastructure — no TI4 rule is interpreted, so no rulings report (orchestrator
  step 1a exemption); the behaviour for an official game must not change.
- Existing gate primitives: `rules_hooks.replaced_by` (`src/core/rules_hooks.py:923`), `inherits_official` (`:956`),
  `hook_component_key` (`:1014`), `variant_active` (`:1022`); keys are `"<category>:<id>"` from
  `registry.variant_replaced` (`src/core/registry.py:151`). `variant_replaced` already holds every category
  (agendas, technologies, public/secret objectives, leaders, units, relics, promissory notes, action cards, explores,
  genericcards, breakthroughs) — only hook code consults it.
- Architecture decision (reviewer T-0077 finding 8, repeated in T-0092): when a registry is in scope, pass it explicitly
  instead of reading the global bound registry. The bound-registry form is only for lookups that have no registry.
- Paths to gate (audit file:line, re-check against the tree):
  - L1 `leaders.register_unlock` / `unlock_predicate` / `refresh_unlocks` (`src/core/leaders.py:41,54-63,130-139,175-193`).
  - L2 hooks with `covers="unlocks:<leader>"` (`muaat.py:499-507` `magmus_unlock`; `declare_core_rule(f"unlocks:…")` in
    `crimson.py:925`, `ralnel.py:805`) — `hook_component_key` returns `unlocks:…`, never in `variant_replaced`, so the
    official hook stays active in PAX.
  - L3 `faction_components._BLOCKERS/_WINDOW_USES/_HOLD_RESPONSES/_STANDING_WINDOWS` (`src/core/faction_components.py:59-68`,
    lookups `:330-369`, `:449-462`); `faction_components.playability` sets `playable=True` after an official window check
    even when `effect_for` is `None` (`:452-462`); `form` hides the manual unlock button when a predicate exists
    (`:420-425`); `cooperative.register_pull_component` / `register_pull` (`src/core/cooperative.py:113-114`).
- Live examples to test: `leaders:ghostcommander`, `leaders:l1z1xcommander`, `leaders:muaatcommander` (unlock),
  `leaders:xxchaagent` (blocker + cooperative pull), `technologies:it` (window use + hold response), `leaders:sardakkhero`
  (window use).

## Steps

1. **F1 gate helper.** In `src/core/variants.py` add `official_active(registry, component_key) -> bool` (False only when
   the key is replaced and not `inherit_official`) and `entry_active(registry, component_key, variant: str | None) -> bool`
   (same semantics as `rules_hooks.variant_active`, for an arbitrary key + variant). In `src/core/rules_hooks.py` add thin
   bound-registry wrappers and make `variant_active` use `entry_active` so there is one definition. Docstrings explain
   when to use which form.
2. **L2.** Treat a hook key `unlocks:<leader_id>` as `leaders:<leader_id>` for the gate (in `hook_component_key` or in the
   gate itself — keep coverage reports correct either way).
3. **L1.** `register_unlock` accepts `variant: str | None = None`; `unlock_predicate` / `has_event_unlock` return only
   entries active for the current component version. `refresh_unlocks` therefore never unlocks a replaced leader by the
   official predicate. `form` must not start offering a manual "claim unlock" button for a replaced leader just because
   its predicate is now gated off (R67 §67.8: no manual fallback) — a replaced leader with no PAX registration is inert.
4. **L3.** Every `faction_components` side registry and `cooperative` pull registration takes an optional `variant=` and
   is looked up through the gate. `playability` must not report `playable=True` for a component whose effect is gated
   off.
5. Tests in a new `tests/test_pax_gate_leaders.py`: for each live example above, PAX registry ⇒ official entry not
   reachable / leader not auto-unlocked / not offered; official registry ⇒ unchanged behaviour (same assertions flip).
   A unit test of `official_active` / `entry_active` for one key of every category in `variant_replaced`, plus a variant
   registration (`variant="black_spectrum"`) being active only in PAX.

## Done when

- PAX: `refresh_unlocks` never unlocks `ghostcommander`, `l1z1xcommander`, `muaatcommander` by the official condition;
  `xxchaagent`'s official blocker and cooperative pull, `it`'s window use and hold response, `sardakkhero`'s window use
  are not reachable.
- Official: every existing leader / faction-component test passes unchanged.
- One gate definition: `variant_active` and every side-registry lookup go through `entry_active`.

## QA

```bash
uv run pytest -q tests/test_pax_gate_leaders.py tests/test_leaders.py tests/test_faction_components.py tests/test_cooperative.py tests/test_variants.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

(If a named test file does not exist, find the module's test file under `tests/` and list it in `## Result`.)

## Out of scope

- Promissory-note conditions, relic registries, agenda riders / covert / Predictive Intelligence (T-0096); exploration,
  `tech_effects`, GLS (T-0097); coverage status and the catalogue-wide guard (T-0098); plots (T-0099); objectives (T-0100).
- Writing any PAX unlock predicate or PAX card effect (stage tickets P2-P7).
- The borrowed-commander ACTION bug in `faction_components.owned` (T-0094) — do not touch `owned()`.
- Frontend.
## Result

Status: implemented, reviewer findings addressed, QA green.

Reviewer findings: (1) `leaders` routes through `entry_active` / `official_active` and ORs the
official + PAX unlock under `inherit_official`; (2) ralnel's `ojz_unlock` has `covers`, crimson
has a HOOK-CANDIDATE note (known, not live); (3) completeness passes its registry; (4) the two
engine call sites pass `scan.ctx.registry`; (5) a missing window registration fails closed in
`playability` and `_use_in_window`; (6) the unused `rules_hooks.official_active` / `entry_active`
wrappers are removed; (7) coverage-key wording corrected: `variant_registered` remaps
`unlocks:<leader>` to `leaders:<leader>`, so a PAX unlock hook counts as the leader's PAX
registration.

### Changed files

- `src/core/variants.py` — one gate definition: `official_active(registry, key)` (delegates to
  `entry_active(registry, key, None)`) and `entry_active(registry, key, variant)`.
- `src/core/rules_hooks.py` — `variant_active_for(hook, registry)` is the single implementation
  and `variant_active` delegates to it; `_gate_key` maps `unlocks:<leader>` to `leaders:<leader>`
  for the gate; `variant_registered(key, variant)` (used by `variant_delta_registered`) applies
  the same remap, so an `unlocks:` PAX hook counts as a registration of the LEADER key in the
  PAX coverage status (`variants.pax_component_status`); `unlock_hook_registered(...)`. The
  unused bound-registry wrappers were removed (callers use `variants.*` directly).
- `src/core/leaders.py` — `register_unlock(leader_id, variant=None)`; `unlock_predicate` and
  `has_event_unlock(leader_id, registry=None)` now go through `variants.entry_active` /
  `official_active`. With `inherit_official` the official predicate/hook stays and the PAX one
  runs beside it (`_any_unlock` ORs the active predicates, like hooks run official-then-delta);
  `claim_unlock` refuses a replaced leader with no PAX unlock (no manual fallback).
- `src/core/hooks/factions/ralnel.py` — `ojz_unlock` now declares `covers="unlocks:<commander>"`,
  so `variant_active_for` and `unlock_hook_registered` see it.
- `src/core/hooks/factions/crimson.py` — HOOK-CANDIDATE comment on `place_breach`: the unlock is
  core-coded, so the gate cannot see it. Known, not live (crimson is not in `pax.json`).
- `src/core/faction_components.py` — `blocker(..., variant=)` / `window_use(..., variant=)`;
  PAX side tables for blockers, window uses, standing/hold/deferred/reserve flags; `_active`,
  `_flag`, `_active_keys`, `_inert` gate every lookup; `_mode`/`_has_window_use` take the
  registry; `form.can_claim_unlock` requires the official version; `playability` marks a
  replaced, unregistered component inert (`playable=False`); a missing window registration fails
  closed in both `playability` and `_use_in_window` (raises, never allows).
- `src/core/cooperative.py` — `register_pull(..., variant=)` / `register_pull_component(...,
  variant=)`; `spec_for(..., registry=)` gates hook and component registrations; every lookup
  (`is_pull`, `_component_targets`, `component_for_others`, `available`, `owned`, `request`,
  `accept`, `_owner_components`) passes the registry where one is in scope and falls back to the
  bound registry where none is.
- `tests/factions/completeness.py` — passes its in-scope registry to `has_event_unlock`.
- `src/engine/legal_social.py` / `src/engine/legal_components.py` — pass `scan.ctx.registry` to
  `cooperative.spec_for` / `component_for_others`.
- `tests/test_pax_gate_leaders.py` — new suite (16 tests): gate for every category in
  `variant_replaced`, `inherit_official` (official predicate kept beside the PAX one), a variant
  registration active only in PAX, the register APIs, event-unlock hooks through `covers`
  (ralnel-style gating and a PAX `unlocks:` hook), and the live examples.

No faction hook file needed `variant=` yet (PAX cards P2-P7 are out of scope); the registration
APIs accept it.

### QA

- `uv run pytest -q tests/test_pax_gate_leaders.py tests/test_leaders.py tests/test_cooperative.py tests/test_variants.py tests/factions`
  → **1835 passed**. `tests/test_faction_components.py` does not exist; the faction-component
  behaviour lives in `tests/test_leaders.py` and `tests/factions/`.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → **6532 passed, 112 skipped**.
- `uv run ruff check <files of this ticket>` / `uv run mypy <files of this ticket>` → no issues.

Tree-wide QA status: `uv run ruff check src tests` currently reports one E501 in
`src/core/tech_effects.py` and `uv run mypy src tests` 13 errors in `src/core/exploration.py` /
`tests/test_pax_gate_exploration_tech.py` — all in the parallel T-0097 builder's in-flight files
(`tech_effects` / exploration), none in this ticket's files. Per the reviewer's instruction they
are reported here and not fixed. The last full `--ignore=tests/engine` run (6532 passed) happened
before those edits landed; the files of this ticket were green in it.

Skipped: none. No frontend change, so frontend QA was not run. `tests/engine/` not run (bot
simulation, untouched by this ticket).

### Open questions

- `crimson.place_breach` unlocks Ahk Siever from core code (no hook, no `covers`): the gate
  cannot stop it, only `has_event_unlock`/UI/claim see the leader as inert. Known and documented
  with a HOOK-CANDIDATE comment; not live (crimson is not in `pax.json`). Follow-up when its PAX
  version is coded.
