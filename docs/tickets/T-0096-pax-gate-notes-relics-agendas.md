---
id: T-0096
title: PAX gate covers promissory-note conditions, relic side registries and agenda core paths
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game a replaced promissory note, relic or agenda/technology never runs its official validation or side
effect under PAX text: official note conditions do not accept or refuse a PAX note, the Titan Prototype blocker and
"agent relic" declaration do not apply to `absol_jr`, the official Dynamis Core on-lost cap does not apply, Covert
Legislation's official hidden-agenda branch and the official rider registry entry do not run for the replaced cards,
and Predictive Intelligence does not add the official +3 votes. An official game behaves exactly as today. No PAX
effect is written here; a replaced card without a PAX registration is inert (R67 §67.8 point 7).

## Context

- Depends on T-0095 (`variants.official_active` / `entry_active` and their `rules_hooks` wrappers). Use them; do not
  write a second gate.
- Source: `docs/rules/R67.md` §67.8 point 7; audit `docs/plans/pax-foundation-audit.md` §2 N1, R1, A1, T1 and §6 F2.
  Pure variant infrastructure — no TI4 rule interpreted, no rulings report (orchestrator step 1a exemption).
- Paths (audit file:line, re-check against the tree):
  - N1 `promissory_play._CONDITIONS` (`src/core/promissory_play.py:62-71`, used `:261-283,325-351`) and
    `_ACTION_BLOCKERS` (`:78-89`). Live PAX-replaced keys with an official condition: `antivirus`, `ambuscade`, `favor`,
    `gift`, `iff`, `malevolency`, `ms`, `ragh`, `spynet`, `tekklar`, `war_funding`.
  - R1 `relic_actions._BLOCKERS` / `_AGENT_RELICS` (`src/core/relic_actions.py:29,49`; `titanprototype` registered in
    `relics_actions.py:463-474`); `relics._ON_LOST` (`src/core/relics.py:27`; `shard`, `dynamiscore` in
    `relics_passive.py:83-86,171-174`); `relic_planets.register` (`relic_planets.py:22`).
    Shard: PAX keeps the official VP-loss clause; R67 §67.4/§67.7 govern Shard — **do not change Shard behaviour beyond
    what the gate does; if gating `shard`'s on-lost would drop the VP loss in PAX, stop and set `blocked`** (the Shard
    relic-id question is open, handoff "Otwarte pytania").
  - A1 `agenda_phase.COVERT_LEGISLATION` branch (`src/core/agenda_phase.py:96-97,886-916`) and `agenda_riders.register`
    (`src/core/agenda_riders.py:44-51`, called `reactions_agenda.py:641-649`).
  - T1 `agenda_phase.PREDICTIVE_INTELLIGENCE` / `PREDICTIVE_VOTES` (`agenda_phase.py:413-424,582,605`) and its API
    exposure (`src/api/web_agenda.py:214-215`).
- Registrations take an optional `variant=` like T-0095, so a later PAX stage ticket can register its own version.

## Steps

1. `promissory_play.py` — conditions and action blockers looked up through the gate; optional `variant=` on registration.
2. `relic_actions.py`, `relics.py`, `relic_planets.py` — same for blockers, agent relics, on-lost, relic planets.
3. `agenda_phase.py`, `agenda_riders.py` — Covert branch and Predictive Intelligence run only when their component is
   official-active; rider registry entries gated by the action-card key.
4. New `tests/test_pax_gate_notes_relics_agendas.py`: PAX ⇒ official entry not reachable for one key of each path
   above (at least 3 notes incl. `malevolency`, `titanprototype`, `dynamiscore`, `covert`, `pi`, `const_rider`);
   official ⇒ unchanged.

## Done when

- PAX: no official note condition, relic blocker/agent/on-lost, covert branch, rider entry or PI vote bonus is reachable
  for a replaced key; the API shows no PI bonus in PAX.
- Official: all existing tests for these modules pass unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Leaders / faction components (T-0095), exploration / tech_effects / GLS (T-0097), coverage + guard (T-0098), plots
  (T-0099), objectives (T-0100).
- Any PAX card effect; the Shard relic-id question.
- Frontend.

## Blocked

The Shard on-lost case (Context, R1) is the blocker the ticket itself named. Measured against the PAX
registry: `variant_replaced["relics:shard"] == "absol"` (the three `absol_shardofthethrone1..3` errata
replace `shard` in place) and `pax.json.inherit_official` is empty. Gating `relics._ON_LOST` through
`variants.official_active` therefore disables the official `shard` on-lost (-1 VP) in PAX, while
R67 §67.4 says the Absol Shard keeps that clause ("lose 1 VP when you lose it").

Question for the orchestrator (the open "Shard copies share relic id `shard`" item in
`docs/handoff/ACTIVE.md`): which of these is the intended fix?
1. register the existing `shard` on-lost callback under `variant="absol"` in
   `src/core/hooks/relics_passive.py` (a PAX registration, but no new effect text), or
2. add `relics:shard` to `pax.json.inherit_official` so the official on-lost stays active next to the
   Absol errata, or
3. exempt `shard` from the on-lost gate until the relic-id question is settled.

Everything else in Steps 1-4 (promissory conditions/blockers, Titan blocker + agent relic, Dynamis Core
on-lost, relic planets, Covert branch, rider registry, Predictive Intelligence + API) has no such
conflict and can be implemented as soon as this is answered. No source file was changed.

**Answer (orchestrator, 2026-12-05):** none of 1-3. Gate `shard` like every other replaced key: in PAX the
official on-lost is off and the Absol Shard is inert until its stage ticket (P6), which also owns the open
relic-id question. Reason: user decision 2026-12-05 — PAX is played only when every card works, so a replaced
card is inert rather than half-official; options 1-2 would code part of a PAX card inside a foundation ticket.
The T-0101 kit and the T-0098 guard will report `relics:shard` as uncoded, which is the truth. Status back to
`in-progress`.

## Result

Implemented the gate in every path named in Steps 1-4, plus the review fixes. All five side registries now
go through ONE helper, `variants.active_entries` (next to `entry_active`): no replacement -> official entry;
replaced -> the variant entry, with `inherit_official` yielding the official entry first and the variant delta
after it; replaced with nothing active -> empty (inert). Every registration takes an optional `variant=` so a
later PAX stage ticket can add its own version.

`## Blocked` above is the written rule: R67 §67.8 "Interim state until a card's stage ticket lands" (user
decision 2026-12-05) says a replaced card with no PAX registration is inert even where the PAX text repeats
part of the official text, and names the two cases tested here: Absol Covert Legislation and the Absol Shard
of the Throne. The tests cite that paragraph; the shared parts come back in P6 as `inherit_official`/PAX code.

Changed files:
- `src/core/variants.py` — additive `active_entries` helper (official first, then variant; one gate definition).
- `src/core/promissory_play.py` — conditions/blockers through `active_entries`; `condition(..., variant=)` /
  `action_blocker(..., variant=)`; `conditions_for` / `action_blockers_for` evaluate every active entry;
  fail-closed `inert` makes a replaced, uncoded note unplayable (`playability` reason + `play` ValueError).
- `src/core/relic_actions.py` — `_BLOCKERS` through `active_entries`; `blockers_for`; agent relic gate; all
  registrations take `variant=`.
- `src/core/relics.py` — `_ON_LOST` through `active_entries`; `lost_effects_for` iterates every active effect;
  explicit `registry` threaded through `transfer` / `purge_relic` / `detach` / `_remove` (bound only when a
  caller has none); canonical `relic_actions.effect_key`. PAX `shard` is inert, official still loses 1 VP.
- `src/core/relic_planets.py` — `_VALUES` through `active_entries`; `value_for` picks the variant value when
  active; canonical `relic_actions.effect_key`; `register(..., variant=)`.
- `src/core/agenda_phase.py` — Covert branch only while `agendas:covert` is official-active; `predictive_ready`
  gated; registry passed explicitly to `predictive_ready` / `agenda_riders.withhold` / `collect`.
- `src/core/agenda_riders.py` — rider registry through `active_entries`; `card_for` / `settle` pick the active
  version; `withhold` / `collect` take an explicit registry; `register(..., variant=)`.
- `src/api/web_agenda.py` — PAX reports `votes: 0` and `ready: false` for Predictive Intelligence.
- `tests/test_pax_gate_notes_relics_agendas.py` — 25 tests: the three note conditions, `fires` blocker,
  inert-note fail-closed, `titanprototype` blocker + agent, `dynamiscore` on-lost, `shard` both ways,
  `thetriad`, Covert, `const_rider` registry + `withhold` + gated `settle`, PI ready/cast/API (+3 official,
  0 PAX), variant registrations for note/on-lost/blocker/agent/relic-planet active only in PAX, and explicit
  registry beating the bound one in both directions.

QA (all run in this session):
- `uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py` — 25 passed.
- `uv run pytest -q tests/test_promissory_play.py tests/test_relics.py tests/test_agenda_phase.py
  tests/test_reactions_agenda.py tests/test_flows_agenda.py tests/test_agenda_deck_variants.py
  tests/test_agendas_smoke.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_tickets.py`
  — 282 passed.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — 6564 passed, 112 skipped.
- `uv run ruff check src tests` — clean.
- `uv run mypy src tests` — clean.

Skipped checks: `tests/engine/` (slow bot/parity simulation; untouched by this ticket, per AGENTS.md).
Open questions: none; the Shard/Covert inert behaviour is the written R67 §67.8 interim rule and is tested.
