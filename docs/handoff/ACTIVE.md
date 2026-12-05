# PAX — brief for a NEW orchestrator (2026-12-05)

Talk to the user in Polish. Never push. Do not resume the old session; the memory is the tickets.

## Stan
Every ticket from the last sessions is committed (T-0084..T-0093, T-0076..T-0078, T-0091) and the tree is
clean except the user's `docs/ANIMATIONS_PLAN.md` (never stage it). 12 PAX cards work numbers-only; every
other PAX card is still text-only.

## Zrobione
- Commits `1cc219f5`, `32da0bc6`, `1dc001cc`, `76e9cfd3`, `d760ac10`, `97b72178`, `77af579a`, `693512d6`,
  `7f022378` — see the last entry of `docs/PROGRESS.md`.
- QA: non-engine pytest 6476 passed / 112 skipped (~75 s, no more hangs), ruff, mypy, tsc, vitest green.

## Do zrobienia
1. Foundation fix from `docs/plans/pax-foundation-audit.md` §6, in this order: F1 (one gate callable from
   non-hook code, S) + F2 (gate side registries, M) + F6 (catalogue-wide guard: a replaced card is PAX code
   or inert, never official logic, M) + F7 (truthful coverage/UI status, S). Then F4 plots, F5
   numbers-from-data, F3 objective variant mechanism (L). Every rules ticket: run the `rulings` agent first
   (`orchestrator.md` step 1a).
2. Small official-game bug (not PAX): a borrowed Alliance commander with a bare ACTION ability appears in the
   component-action modal (`frontend/.../TurnControls/componentActions.ts:110-115`) but `faction_components.owned`
   (`src/core/faction_components.py:240-243`) rejects it → 422. Run `rulings` (R_leaders, C_promissory_notes)
   before the ticket. Also compact leader rendering drops the alliance marker (`Leaders.tsx:158-160`).
3. T-0087 backend error messages (queued, open). T-0082/T-0083 lore, T-0081 designer (ask Claude usage % first).
4. Then P2..P7 per `docs/plans/pax-dodatek-plan.md` ch. 10, each card per R67 §67.8 (7 points).

## Decyzje
- `docs/rules_tirules` outranks our R sections (AGENTS.md is git-ignored — local only).
- R67 §67.6 Alliance = official note, BSP texts are commander reminders, commander text governs (L1Z1X differs).
- R67 §67.8 point 7; the user does not play PAX before 1.0 → uncoded cards stay inert, no manual fallback.
- Keep every PAX card, but watch X-89, Predictive Intelligence, Impulse Core, Silver Flame
  (`docs/plans/pax-strength-scan.md`).
- E-Res Siphons YYY + 3 TG data is correct.

## Otwarte pytania
- Shard copies share relic id `shard` (blocks P6, still open).
- BSP commanders run official hooks and unlocks (Muaat, Creuss, L1Z1X unlock differs) — P5 debt.
- Galvanize/Lead per-token trigger only for strategy tokens (P3).
- `tests/engine` not re-run under the new 300 s pytest-timeout — check once.
- explore's `graphify` shell access was denied last run although `.opencode/agents/explore.md` allows
  `graphify *` — check; explore's `git status` is rejected by the scanner (uses `git diff --stat`).

## Pliki
docs/plans/pax-foundation-audit.md
docs/PAX_COVERAGE.md
docs/rules/R67.md
docs/WARIANTY.md
docs/plans/pax-strength-scan.md
docs/plans/pax-baseline-stats.md
docs/plans/card-text-notes.md
.opencode/agents/orchestrator.md
