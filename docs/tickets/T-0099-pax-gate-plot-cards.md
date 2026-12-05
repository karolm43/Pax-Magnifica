---
id: T-0099
title: Plot cards obey the PAX gate — official Firmament/Obsidian plot logic is off for replaced plots
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the five Black Spectrum plot cards never run the official plot logic (Enervate, Siphon, Seethe, Assail,
Extract) under their PAX text; until a PAX stage ticket codes them they are inert. In an official game every plot works
exactly as today. A later PAX ticket can register its own plot logic under `variant="black_spectrum"`.

## Context

- Depends on T-0095 (`variants.official_active` / `entry_active`, `rules_hooks.variant_active`). Use them.
- Source: `docs/rules/R67.md` §67.8 point 7; audit `docs/plans/pax-foundation-audit.md` §2 P1 and §6 F4.
  Pure variant infrastructure — no rulings report (orchestrator step 1a exemption).
- Data: `assets/config/pax.json:120-126` (`cards.genericcards`: `bsp_assail`, `bsp_enervate`, `bsp_extract`,
  `bsp_seethe`, `bsp_siphon`), replacing official plot ids in place
  (`assets/data/genericcards/black_spectrum_firmament_plots.json:7,15,23,31,39`). Check the exact
  `registry.variant_replaced` keys (`genericcards:<official id>`) on a live PAX registry.
- Hooks with the official behaviour, keyed by hardcoded plot ids (`src/core/hooks/factions/firmament.py:110`) and
  **without `covers`**: Enervate `enervate_free` (covers only `abilities:marionettes`, `:403-411`) and
  `enervate_leadership` (no covers, `:414-420`); Siphon `@on_event(COMMODITIES_GAINED)` (`:430-438`); Seethe reveal and
  status hooks (`:471-496,533-565`); Assail `@register(POINT_ROLL_VS_PLAYER)` (`:571-575`); Extract reveal/gain
  (`:578-650`, `_EXTRACT_COST = 4` at `:132`). Also check Obsidian hooks and `src/core/plots.py:24-42` for plot-id
  keyed behaviour.
- A hook has one `covers`; where a hook serves an ability **and** a plot (Enervate + Marionettes), split it or check the
  plot key inside through the gate — the Marionettes ability itself is not replaced and must keep working.

## Steps

1. `firmament.py` (and Obsidian / `plots.py` where they hold plot-keyed behaviour) — every plot-specific path is gated by
   `genericcards:<plot id>`: `covers=` where the hook is plot-only, an explicit gate check where it is shared.
2. Make sure `rules_hooks.hook_component_key` / coverage treat `genericcards:` keys correctly (add the category where
   needed so `variant_active` can fire).
3. New `tests/test_pax_gate_plots.py`: for each of the 5 plots, PAX ⇒ the official effect does not happen (e.g. Siphon
   gives nothing on commodities gained, Extract does not charge 4, Assail adds no roll); official ⇒ existing behaviour.
   Marionettes still works in PAX.

## Done when

- PAX: no official plot effect for the 5 replaced plots; Marionettes and non-plot Firmament/Obsidian abilities unchanged.
- Official: existing Firmament/Obsidian tests pass unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_firmament.py tests/factions/test_flows_firmament.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

(Use the real Firmament/Obsidian test file names; list them in `## Result`.)

## Out of scope

- Coding the Black Spectrum plot effects (P5/P6). Malevolency note (T-0096). Frontend (`Plot.tsx` already shows PAX text).

## Result

Status: review (after the review fixes below). The five plot ids keep their official data ids under
PAX (the errata overwrites them in place), so `plots.plot_deck` still returns
`assail`/`enervate`/`extract`/`seethe`/`siphon` and the official hooks ran on PAX text. Every
plot-keyed hook now declares `covers="genericcards:<plot>"`, which
`rules_hooks.hook_component_key` passes straight to `variants.entry_active`, so the T-0095 gate
fires with no second definition. `rules_hooks.py` and `plots.py` needed no change: `covers` already
carries the category, every plot hook has one, and `plots.py` is data-driven.

Changed files:

- `src/core/hooks/factions/firmament.py`
  - `covers="genericcards:<id>"` on Enervate (`enervate_free`, `enervate_leadership`), Siphon
    (`siphon`), Seethe (`seethe_reveal`, `seethe_status`, `seethe_destroy`), Assail (`assail`),
    Extract (`extract_reveal`, `extract_gain`).
  - The shared The Blade's Orchestra hook is NOT gated at the caller: it reaches whatever reveal
    hook is active for the plot version in play (official Seethe/Extract reveal today, a future
    `variant="black_spectrum"` one later). `puppeted()` (Marionettes) stays ungated, so
    control-token reads work in both modes.
  - No separate Obsidian hook file exists - `firmament.py` serves both sides.
- `tests/test_pax_gate_plots.py` (new):
  - per-plot gate check (official hook active official / inactive PAX);
  - pinned plot-hook set (`PLOT_HOOKS`: 9 function -> plot/cover pairs) plus a source scan that fails
    any Firmament/Obsidian hook touching a plot id without a `genericcards:` covers (Blade's
    Orchestra whitelisted as the shared reveal caller);
  - Blade's Orchestra flip of Seethe and Extract still reaches the official reveal hook (asserts the
    pending offers before accepting - `_obsidian` is not used and nothing is wiped), while under PAX
    no official offer appears and nothing is destroyed/taken;
  - PAX registration under `genericcards:<id> + variant="black_spectrum"` is active only in PAX;
  - PAX/official behaviour for Siphon tg, Assail modifier, Enervate free secondary + Leadership
    primary, Extract reveal and the 4-resource gain, Seethe reveal and status infantry;
  - Marionettes still puppets revealed plots in PAX; a non-plot Firmament ability stays active in PAX.
- `docs/pokrycie_hookow/hooki.md` - regenerated with
  `uv run python -m src.audit.hook_coverage --write` (shows `genericcards:` covers on the plot
  hooks; the same regeneration also picked up another builder's `unlocks:ralnelcommander` row).
- `docs/tickets/T-0099-pax-gate-plot-cards.md` (status + this section only).

QA (this session):

- `uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_firmament.py tests/factions/test_flows_firmament.py`
  -> 69 passed.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 6573 passed, 0 failed,
  112 skipped.
- `uv run ruff check src/core/hooks/factions/firmament.py tests/test_pax_gate_plots.py` -> no issues.
- `uv run mypy src/core/hooks/factions/firmament.py tests/test_pax_gate_plots.py` -> no issues.
- `uv run ruff check src tests` -> 1 failure outside this ticket's scope:
  `tests/test_pax_catalogue_guard.py:538:101 E501`; `uv run mypy src tests` -> 1 error outside scope:
  `tests/test_pax_catalogue_guard.py:234` (`_instant_handler` arg type). That file belongs to a
  parallel builder (T-0098), is untouched by this ticket, and is reported rather than fixed.

Skipped: `tests/engine/` (excluded by the ticket's QA command); frontend QA (backend-only ticket).
`_EXTRACT_COST` left for the stage ticket as instructed.

Open questions: none.


