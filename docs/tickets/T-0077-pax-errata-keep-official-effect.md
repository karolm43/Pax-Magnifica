---
id: T-0077
title: A PAX errata can keep the official effect and add only the difference
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

Most PAX cards keep the official text and add a condition or an effect. A PAX version must be able to reuse the
official effect code and register only its extra behaviour, instead of losing the official effect entirely as it
does today. An official game must not see any PAX behaviour.

## Context

- Rules: `docs/rules/R67.md` §67.8; plan `docs/plans/pax-dodatek-plan.md` chapter 9 point 4 and the coding
  principle in chapter 1 ("take the official effect, extract the shared part, change only the difference").
- Gate today: `src/core/rules_hooks.py:896-919` (`variant_active` vs `registry.variant_replaced`),
  `effect_for` / `inputs_for` behave the same (`docs/WARIANTY.md`). Registry recipe:
  `docs/ARCHITEKTURA_KODU.md` §3a.
- Depends on T-0075 (content set, `assets/config/pax.json`). Read its `## Result` first.

## Steps

1. `assets/config/pax.json` — a per-card field (e.g. `inherit_official: true`) meaning "official hooks/effects
   stay active for this card in PAX". Default false (today's behaviour).
2. `src/core/rules_hooks.py` and the effect/inputs registries — when the flag is set, the official hooks stay
   active and hooks registered for the PAX version (`variant="pax"` or the existing variant marker) run in
   addition. Order: official first, PAX delta second, unless a hook declares otherwise.
3. Document the pattern in `docs/WARIANTY.md` (English): how to code a PAX card as official + delta, with one
   short example.
4. `tests/test_pax_errata_inherit.py` with a test-only fake component (no real card logic):
   - PAX + `inherit_official` → official hook and delta hook both fire;
   - PAX without the flag → only the PAX hook fires (today's behaviour);
   - official game → only the official hook fires, the delta never runs.

## Done when

- The three cases pass and the existing variant routing tests stay green.
- `reviewer` sees no change to official game behaviour (the orchestrator runs it).

## QA

```bash
uv run pytest -q tests/test_pax_errata_inherit.py tests/test_pax_content_set.py tests/test_variants.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding any real PAX card (comes in P1's numbers-only ticket and later stages).
- Frontend, `docs/rules/*`, `docs/plans/*`.
