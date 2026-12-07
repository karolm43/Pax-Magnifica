---
id: T-0199
title: PAX relic partials - Maw of Worlds "exhaust this instead", Lightrail Ordnance purge
status: open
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
