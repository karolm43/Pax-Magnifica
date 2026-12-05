# PAX — brief for a NEW orchestrator (2026-12-05)

Talk to the user in Polish. Never push. Do not resume the old session; the memory is the tickets.

## Stan
The PAX foundation gate is committed (`8aecd145`, tickets T-0094..T-0101, T-0107). A parallel session holds
uncommitted T-0102..T-0106 work; its changes and test failures are theirs, not ours. 12 PAX cards coded,
222 text-only.

## Zrobione
- One PAX gate in `src/core/` (`variants.official_active` / `entry_active` / `active_entries` / `pax_registered`);
  a replaced PAX card without PAX registration is inert (R67 §67.8 "Interim state").
- Guards: `tests/test_pax_catalogue_guard.py`, `tests/test_pax_literal_guard.py`.
- Card test kit `tests/pax_kit.py`; recipe in `docs/WARIANTY.md` ("Testing a PAX card").
- Plan + audit docs: `docs/plans/pax-dodatek-plan.md`, `docs/plans/pax-foundation-audit.md`; state in last
  `docs/PROGRESS.md` entry.

## Do zrobienia
1. PAX stage tickets P2..P7 per `docs/plans/pax-dodatek-plan.md` ch. 10 — **batches, not one card per ticket**
   (user decision 2026-12-05): one ticket = 5-15 cards sharing one mechanism (e.g. the changed-number objectives,
   the unit upgrades, one faction's leaders), ~20-30 tickets total. Rulings agent once per batch. Each card still
   meets R67 §67.8 (7 points) and gets its own `PaxCardCase` in the batch's test file (`tests/pax_kit.py`). QA during
   the batch: only the batch test file + the touched module's tests (seconds); full non-engine suite, ruff and mypy
   **once at the end of the batch**, never after every card. First step of the next session: split the 222
   text-only cards (`docs/PAX_COVERAGE.md`) into batches in `docs/tickets/QUEUE.md`. Class C combos from T-0107 Context
   (Helmsman/Helix + Antimass Deflectors, Cabal spacedock2, Naalu gift, Bastion helios2, Emelpar, Winnu
   Imperator) are checked inside that card's stage ticket.
2. Cards are good night-queue material (builder only) — append to `docs/tickets/QUEUE.md`.
3. Then T-0087 (error messages); T-0082/T-0083 lore; T-0081 designer (ask Claude usage % first).

## Decyzje
- User does not play PAX until every card works — no manual fallback, uncoded cards stay inert.
- Report format: `.opencode/agents/orchestrator.md` "How to report" — status line with tickets done/left,
  player terms, in-game names, no file lists.
- `docs/rules_tirules` outranks our R sections.
- Absol Shard and Covert stay inert until P6.

## Otwarte pytania
- Shard copies share relic id `shard` — blocks P6.
- BSP commanders' PAX unlock predicates unresolved — P5 debt.
- `tests/engine` not re-run under the 300 s timeout; check once.
- DMZ in PAX still attaches from PAX data (accepted: data-driven, same clause) ⚠️ ASSUMPTION.

## Pliki
docs/PROGRESS.md
docs/rules/R67.md
docs/WARIANTY.md
docs/PAX_COVERAGE.md
docs/plans/pax-foundation-audit.md
docs/plans/pax-dodatek-plan.md
tests/pax_kit.py
.opencode/agents/orchestrator.md

## Parallel session (do NOT stage)
T-0102..T-0106 tickets + their uncommitted hunks, incl. one in `docs/pokrycie_hookow/hooki.md`
(Cabal ruling 1.2→2.2); `docs/ANIMATIONS_PLAN.md`; `tmp_cmd_scan*.py`. Its
`tests/test_settle_label_classification.py` failure is theirs.
