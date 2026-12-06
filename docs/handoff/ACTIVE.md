# Two blocks open — read both (updated 2026-12-06 evening)

## A. Faction animations (current, user: "animations first; PAX waits for DeepSeek")

- Plan: `docs/ANIMATIONS_PLAN.md` § "Decisions so far" (31 `new`, 15 redraws, drops). Old brief
  `docs/handoff/ANIMATIONS_PAUSED.md` is superseded by this section.
- Done and committed: T-0131 (five drops), T-0137 + T-0138 (Super Dreadnought, commit `40d3087e`). In review:
  T-0132 (fact sheet, Savant; spot-check 2-3 rows before relying on it).
- **U1 is now motion only** (user 2026-12-06, `docs/ANIMATIONS_PLAN.md` U1 bullets "Final how" + "Widened"): no hull
  parts; per unit and version: engines, own shot (off-hull shots work for infantry/PDS/docks), entrance, aura for II,
  battle-only size step, movement. Pattern + reusable resolver (`shared/ui/Unit/factionUnit.ts`, per-unit row in
  `engines.ts`) in T-0138 `## Result`. U1 covers 16 faction units (8 added: Hel-Titan, Saturn Engine, Dimensional
  Tear, Hybrid Crystal Fighter, Advanced Carrier, Helios, Exile, Linkship). Flagships/mechs out of U1.
- Next, one designer (Opus) at a time, ask the Claude usage % before each start (26 % at 2026-12-06 evening):
  the other 15 U1 units in tickets of 2-3 units (+ The Table's Grace), each unit's shot distinct from all others;
  then T-0133..T-0136 redraws; then gap tickets for the 16 items in T-0132 "Gaps"; then the remaining `new` items.
- Unanswered: PAX faction units (Absol, Black Spectrum) are not in U1 because those sources are disabled - ask.
- OpenCode Go balance was empty at 2026-12-06 evening (explore failed); Savant still worked.
- Models: Beam (`opencode-go/beam-contributor`) only for small tickets and always re-check its diff (it left dead CSS
  in T-0131); Savant (`opencode-go/subq-savant-1.4-free`) for reading/review. The default DeepSeek agents have no
  quota: pass `model` explicitly.
- Each designer ticket ends with R64 / `ANIMATIONS_LORE.md` row texts in `## Result`; scribe pastes them.

## B. PAX — brief (after the 2026-12-06 day session, waiting for DeepSeek)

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
