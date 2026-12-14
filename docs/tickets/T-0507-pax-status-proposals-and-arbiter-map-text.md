---
id: T-0507
title: Apply the five proposed PAX ruling statuses; Imperial Arbiter map text matches its card
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

Five PAX rulings still read "todo" although the PAX slices T-0371 and T-0386 found the test or reason that closes them,
and the Imperial Arbiter law shows a map summary ("initiative value equal to the influence spent") that contradicts its
own card text ("equal to or less than the influence spent"). A player reading the map would think the swap is stricter
than it is. This ticket applies the five statuses (after checking each citation) and fixes the summary text.

## Context

- `tests/pax_rulings_status.json` entries with `status: todo` (whole file has exactly 5):
  - `C_agendas/publicize-weapon-schematics/1` (`:36-39`) - T-0371 proposed `not-engine` ("physical unused-colour marker
    has no backend field"), `docs/tickets/T-0371-*.md:113-115`.
  - `C_agendas/search-warrant/5` (`:45-48`) - T-0371 proposed `covered-by-flow` with
    `test_pax_agendas_3::test_search_warrant_every_token_holder_may_take_the_returned_secret` (`T-0371-*.md:87,109-112`).
  - `C_relics/tyrant-s-lament/6`, `/7`, `/15` (`:164-175`) - T-0386 proposed `covered-by-flow`
    (`docs/tickets/T-0386-*.md:100-113`).
- Guard: `tests/test_pax_ruling_coverage.py` (status contract: `covered-by-flow` names the test in `test`; `not-engine`
  needs a `reason`; every entry needs `reason`). Read the header entry of the JSON for the format.
- Arbiter: `assets/data/agendas/absol.json:236-244` (`absol_arbiter`): `text1` "equal to or less than the influence
  spent"; `mapText` "equal to the influence spent". `text1` is the card text and wins. Check who reads `mapText`
  (`rg -n "mapText" src frontend/src scripts`) and whether a generated mirror must be regenerated (e.g.
  `scripts/sync_card_texts.py`); the code behaviour must already allow "equal to or less" - confirm with
  `rg -n "absol_arbiter|arbiter" src/core` and a test, do not change behaviour here.

## Steps

1. For each of the 5 entries: open the cited test (or read the reason), confirm it really proves the ruling text in
   `docs/rules_pax/` / `docs/rules_tirules/`; then set the proposed status with `test` / `reason`. If a citation does not
   prove it, leave `todo` and say why in `## Result`.
2. `assets/data/agendas/absol.json` - `absol_arbiter.mapText`: "equal to or less than the influence spent".
   Regenerate any mirror that copies `mapText`.
3. If no test proves the "equal to or less" swap, add one to the existing Arbiter test file (find it with
   `rg -ln "absol_arbiter" tests`).

## Done when

- `tests/pax_rulings_status.json` has 0 `todo` entries, or each remaining one has a written reason in `## Result`.
- The Arbiter map summary says "equal to or less than"; a test proves the swap accepts a lower initiative.

## QA

```bash
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_pax_agendas_3.py
uv run python -m src.audit
```

## Out of scope

- Any `src/core/` behaviour change (a failing proof goes to the director).
- Other agenda texts.

## Result

Changed files: `tests/pax_rulings_status.json` (5 entries, 0 `todo` left),
`assets/data/agendas/absol.json` (`absol_arbiter.mapText` only),
`tests/test_pax_agendas_2.py` (one new Arbiter test). No `src/` change (the
anti-vacuity mutation below was reverted by editing the file back; `git diff`
on it is empty). No frontend file changed: `uv run python
scripts/gen_frontend_mirrors.py` rewrote all 15 mirrors byte-identically
(`git status` clean under `frontend/src/entities/data/`) because the `absol`
source is not in `assets/enabled_sources.json`, so `absol_arbiter` has no
mirror entry; `scripts/sync_card_texts.py` does not sync `mapText` at all
(its agendas spec carries only name/type/target/text1/text2). Runtime readers
of `mapText` (`src/api/web_agenda.py:92`, the PAX overlay via
`assets/config/pax.json`) serve the asset text directly, so the fix reaches
players without a mirror.

### Per-entry verdict (each citation opened and body-checked)

- `C_agendas/publicize-weapon-schematics/1` → `not-engine` ACCEPTED. Ruling
  (`docs/rules_pax/C_agendas.md:499-500`, FAQ `SOURCE_absol_faq.md:177-178`):
  a unit from an unused player colour is placed on the card to mark the elected
  type. No such marker field exists in `src/` (grep: no unused-colour/marker
  for schematics); the elected type is the law value, asserted as
  `agenda_laws["schematics"] == "cr2"` in
  `tests/test_pax_agendas_4.py:2366` (`test_pax_schematics_every_player_ignores_and_top_voter_gains_without_prerequisites`).
- `C_agendas/search-warrant/5` → `covered-by-flow` ACCEPTED. Ruling
  (`C_agendas.md:560-561`): several token holders are asked in initiative order
  from the speaker, first refusal first, untaken card passes on. Cited test
  `tests/test_pax_agendas_3.py:1168` (`test_search_warrant_every_token_holder_may_take_the_returned_secret`):
  speaker is p2, holders p2 (placed by the resolution) and p3 (placed manually
  BEFORE the reveal) - the first offer is p2's, so the order is not placement
  order; p2 takes `held[0]`, the untaken `held[1]` then goes to p3. It would
  fail if the order were reversed or the untaken card did not pass.
- `C_relics/tyrant-s-lament/6` (Assail cannot choose it) → `covered-by-flow`
  ACCEPTED. `tests/factions/test_flows_firmament.py:387` asserts
  `tyrantslament` is never among Assail's offered ship types (destroyer is),
  nor in the puppet's destroy pick, and the Tyrant survives at 1.
- `C_relics/tyrant-s-lament/7` (Siphon cannot take the card) →
  `covered-by-flow` ACCEPTED. `tests/test_pax_relic_immunity.py:769` asserts
  the offered relics are exactly `{quantumcore}`, accepting the Tyrant relic
  raises `ValueError`, and Quantumcore is taken.
- `C_relics/tyrant-s-lament/15` (owner's own Scuttle cannot target it) →
  `covered-by-flow` ACCEPTED. `tests/test_pax_relic_immunity.py:329` asserts
  Scuttle inputs exclude the Tyrant (destroyer offered) and `scuttle(...)` on
  it raises `ValueError`.

### Arbiter text + behaviour

`absol.json:243` `mapText` now reads "equal to or less than the influence
spent", matching `text1`. Behaviour already allowed it
(`src/core/hooks/agendas_pax_2.py:982,1000`: refuses only initiative above the
declared/paid influence), so no behaviour change was needed. New test
`test_arbiter_swap_accepts_initiative_below_the_influence_spent`
(`tests/test_pax_agendas_2.py`, cited on `C_agendas/imperial-arbiter/3`):
spending 3 influence (p1's influence-3 planet) takes p2's initiative-1 card;
both hands, planet exhaustion and the strategy-token spend asserted.

### Anti-vacuity

- Mutation (edit tool, `src/core/hooks/agendas_pax_2.py`): the two
  `initiative > influence` / `initiative > paid` guards temporarily changed to
  equality-only (`initiative != influence`, `initiative != paid`). Run:
  `uv run pytest -q tests/test_pax_agendas_2.py::test_arbiter_swap_accepts_initiative_below_the_influence_spent`
  → FAILED: `ValueError: Choose a strategy card with an initiative no higher
  than the influence spent.` at `agendas_pax_2.py:983` (1 failed).
- Restored both lines by edit; `git diff -- src/core/hooks/agendas_pax_2.py`
  empty. Same command → `1 passed`.

### QA

- `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_pax_agendas_3.py tests/test_pax_agendas_2.py tests/factions/test_flows_firmament.py::test_pax_assail_cannot_name_the_tyrants_lament tests/test_pax_relic_immunity.py::test_siphon_cannot_take_a_relic_unit_card tests/test_pax_relic_immunity.py::test_scuttle_cannot_pick_the_tyrant tests/test_frontend_mirrors_sync.py tests/test_card_text_sync.py` → 198 passed.
- `uv run python -m src.audit` → `Wynik: OK` (pre-existing warnings only).
- `uv run ruff check tests/test_pax_agendas_2.py` → all checks passed.
- `uv run mypy tests/test_pax_agendas_2.py` → success, no issues.
- `uv run python scripts/gen_frontend_mirrors.py` → mirrors byte-identical, no diff.
- Skipped: frontend `tsc`/eslint/vitest (no frontend source changed; parallel
  designer work in `offers/`, `setup/`, `StrategyCardTable/` untouched) and the
  full backend suite (ticket QA is targeted).

Open questions: none.
