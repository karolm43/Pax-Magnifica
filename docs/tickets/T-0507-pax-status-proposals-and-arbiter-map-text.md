---
id: T-0507
title: Apply the five proposed PAX ruling statuses; Imperial Arbiter map text matches its card
status: open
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
