# PAX — brief for a NEW orchestrator (after the 2026-12-06 day session)

Talk to the user in Polish. Never push. Do not resume old sessions; the memory is the tickets,
`docs/tickets/QUEUE.md` (read it first) and `docs/PROGRESS.md` (last section).

## Stan
- Everything is committed locally (HEAD after the docs commit of 2026-12-06). The tree is clean except builder
  debris in the root (`own.patch`, `paxdump*.txt`, `tmp_pax_debug.py`: delete after a glance) and
  `tmp_cmd_scan*.py` (another session; leave them).
- Full non-engine suite 8579 passed / 112 skipped; `ruff check src tests` and `mypy src tests` clean.
- `docs/PAX_COVERAGE.md`: 190 coded, 16 partial, 28 text-only (the 28 = T-0119 + T-0126).
- Done today: T-0114, T-0125, T-0128, T-0129 (`done`); T-0116 and T-0130 at `status: review`.
- Models: DeepSeek quota was out. Sonnet (Claude) = best builder for big batches; Beam (free, OpenCode Go
  `opencode-go/beam-contributor`) = small precise tickets only; it over-reports and skips tests, so always check
  its diff and run a clean checkout. Savant (free, `opencode-go/subq-savant-1.4-free`) = an excellent reviewer and
  rulings reader. The user allowed both free models (their prompts go to training).

## Do zrobienia (in order)
1. T-0116 independent review: a Savant review (`ses_db554d5e7ffeC0qjVX8lyvgm5y`) was running at shutdown. Its
   result may be lost, so re-run `reviewer` on `98c3eee^..b399f469` (T-0116 files), fix the findings, close.
2. T-0130 independent review (`cbf34d96`, small), close.
3. T-0126 (13 heavy Absol agendas) and T-0119 (15 promissory notes) are big batches → DeepSeek or Sonnet, one at
   a time, review by Savant. Ask the user for the Claude usage % before any Sonnet worker.
4. New ticket: per-unit immunity for Tyrant's Lament (anomalies, decided as "all anomaly effects"; action cards;
   own faction abilities and technologies) and Plenary Orbital (opponent's action cards).
5. Small follow-ups (T-0128 and T-0129 nits) and the partial-card mechanics list: QUEUE.md "Follow-ups".

## Decyzje (2026-12-06)
- All curated night readings accepted, except: Lazax Gate Folding (extra infantry while the Custodians token is
  on Mecatol Rex or held by another player), Dimensional Splicer (the Creuss player assigns), Incentive Program
  (top voter chooses), Support for the Throne vs Absol VP loss (plain VP loss, tokens untouched).
- Plenary Orbital = space dock for every rule; Tyrant's Lament = non-fighter ship in the fleet pool.
- Never resume the old DeepSeek sessions `ses_db71dc0b…` / `ses_db6f0251…`.

## Otwarte pytania (for the user)
- T-0125 decision 13: official Nexus Sovereignty now finds the Mallice tiles (it never did before). This is an
  official behaviour change; confirm.
- T-0116 `## Decisions for review` (9 readings, e.g. a Letani killed in ground combat is not a "destroyed
  structure" for Moll Terminus); T-0125 `## Decisions for review`.

## Pliki
docs/tickets/QUEUE.md
docs/tickets/T-0116-pax-mechs-and-breakthroughs.md
docs/tickets/T-0130-pax-incentive-program-choice.md
docs/tickets/T-0119-pax-promissory-notes.md
docs/tickets/T-0126-pax-absol-heavy-agendas.md
docs/PAX_COVERAGE.md
