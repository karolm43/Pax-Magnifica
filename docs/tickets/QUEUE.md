# Night queue — PAX card batches (2026-12-05 → 06)

Status at the end of the night (DeepSeek limit hit ~02:00): see the tables. `done` = committed and closed after a
review round. Every batch goes through: builder → reviewer (DeepSeek) → fix round → close.

Per batch (user decisions 2026-12-05): rulings report is in the ticket `## Context`; one `PaxCardCase` per card;
during the batch only the batch test file + touched module tests; once at the end: full non-engine suite, `ruff`,
`mypy`, `uv run python -m src.audit.pax_coverage --write`. Gap policy: text silent ⇒ closest official rule /
ruling, recorded in the ticket's `## Decisions for review` for the user's morning review. A card with no
reasonable analogue stays `text-only` (explained in `## Result`); the batch goes on. Green ⇒ the builder commits
**only the batch's files** locally (not `docs/PAX_COVERAGE.md`; the orchestrator regenerates it), **never push**.
**Stage only your own hunks of a shared file** — `git diff <file>` → drop foreign hunks → `git apply --cached`,
check `git diff --cached <file>`. Every commit must pass its own guards on a clean checkout
(`tests/test_pax_literal_guard.py`, `tests/factions/test_flow_coverage.py`).
**A card with any un-automated clause is declared `partial`** (`rules_hooks.declare_partial(..., variant=)`), never
`coded`; the user plays PAX only when every card fully works.

Lessons from the reviews (apply in every batch): (1) each card's PAX rule goes into a `docs/rules/R<NN>.md` entry;
(2) a `PaxCardCase` drives the real effect path (dice rolled, units moved, VP scored), not hook return values;
(3) an offer is shown only when it has a legal answer (affordability, targets, the real ctx of the real firing site);
(4) no copied helpers — payment, unit sets, structure checks, source ids come from their central module; (5) check
`docs/rules_tirules/R_elimination.md`, `R_neutral_units.md`, `R_coexistence.md` for "another player", "home system"
and "controlled planet"; (6) register every PAX hook with the entry's real source (`variants.required_entry_source`
— `absol` vs `black_spectrum`) and test that each clause fires; (7) PaxCardCases for player-usable cards pass
`mechanisms` (playability, bot-legal-moves); (8) no Activity fact streams for bulk status-phase readying; (9) card
numbers via `card_amounts` where parseable.

## Done (13 batches + T-0127)

| Ticket | Batch | Partial cards |
|---|---|---|
| T-0108 | Public objectives (16) | — |
| T-0109 | Secret objectives (18) | — |
| T-0110 | Generic technologies A (10) | Graviton Laser System |
| T-0111 | Generic technologies B (9) | Integrated Economy, X-89 Bacterial Weapon |
| T-0112 | Capture mechanics + 7 capture cards | — |
| T-0113 | Space dock treated as home + 7 upgrades | Prototype War Sun II |
| T-0115 | Action cards + plot cards (13) | Confusing Legal Text, Assail, Enervate |
| T-0117 | Leader unlocks + leaders A (11) | Claire Gibson |
| T-0118 | Leaders B (11) | — |
| T-0120 | Exploration + relics A (11) | — |
| T-0121 | Relics B (12) | Maw of Worlds, Lightrail Ordnance, Plenary Orbital, Tyrant's Lament |
| T-0122 | Agenda mechanics + Absol batch 0 (10) | — |
| T-0123 | Absol directives and revotes (12) | — |
| T-0124 | Absol ministers, Crisis Pact, Arbiter, Political Secret (11) | Minister of Antiquities, Minister of Policy |
| T-0127 | Settle-label guard fix (infra) | — |

## Interrupted mid-work by the DeepSeek limit (uncommitted hunks in the tree)

| Ticket | State | Resume |
|---|---|---|
| T-0114 | Faction technologies committed (`5a3d1445`, `45f2e7bf`); **review-fix round half done**, hunks in faction hooks, `economy.py`, `movement.py`, `transaction`-related, flows, `test_pax_tech_faction.py`, `R62.md` | Send "continue the review fixes, then commit own hunks" to builder session `ses_db71dc0b1ffe9nj4ZVXiiEIvJf` (findings are in that session; summary in this file's history and the ticket) |
| T-0125 | Absol law tokens **half built**, nothing committed: new `src/core/law_tokens.py`, `hooks/agendas_pax_3.py`, hunks in `agenda_phase.py`, `agenda_tally.py`, `game_state.py`, `rules_hooks.py`, `api/routers/agenda.py`, `api/bot_http.py`, `api/schemas/setup.py`, `engine/legal.py`, `engine/actions.py`, `agendas_laws.py`, `plots.py`, `secret_objectives.py`, `strategy_phase.py`, `card_amounts.py` | Send "continue T-0125 from the working tree" to builder session `ses_db6f0251bfferTHrKtXSLmENjm` |

Which hunk belongs to which of the two: T-0114 = faction hooks / economy / movement / flows / R62 /
`technologies_pax.py` / `test_pax_tech_faction.py`; T-0125 = everything agenda / law / api / engine listed above.

## Still open

| Ticket | Batch | Depends on |
|---|---|---|
| T-0116 | Mechs + breakthroughs (11) | T-0114 fixes committed (same faction files) |
| T-0119 | Promissory notes (15) | T-0114 fixes committed |
| T-0126 | Heavy Absol agendas: Emergency Session, Pax Magnifica, Absol-only (13) | T-0125 |

## Morning review plan (user decision 2026-12-05)

One Claude review (Sonnet is enough) only on the commits that build shared core mechanics used by many cards:
T-0113 (space dock treated as home), T-0112 (capture), T-0117 (PAX leader unlocks), T-0122 (top voter / notes in
vote order), T-0125 (law control tokens, once committed). Ask the user for the Claude usage % first.

## Fallback if DeepSeek hits its limit (user decision 2026-12-06)

Builders may run on Claude Sonnet (`claude-agent/sonnet`): one at a time, at most 1-2 batches, then stop and write
the handoff. Never Opus for builders. Used once on 2026-12-06 (T-0121 review fixes, `4d57839e`).

## Follow-ups found during the night

- New ticket needed: `tyrantslament` and `plenaryorbital` are missing from `unit_catalog.PLACEMENT_BY_BASE_TYPE`,
  so combat/fleet code does not treat Tyrant's Lament as a ship and base-type checks do not treat Plenary Orbital
  as a space dock — neither relic unit is really playable until fixed.
- Partial cards (table above) need their missing mechanics: structure hit assignment (GLS), hit to an undamaged war
  sun (PWS2), land infantry along the path (Claire Gibson), proponent/dissenter override (Confusing Legal Text),
  flagship ability copy (Assail), several borrowed actions per reveal (Enervate), production placement field
  (Integrated Economy), "would be destroyed" step (X-89), "would exhaust" window (Maw of Worlds), at-any-time relic
  route (Lightrail), per-unit action-card immunity (Plenary Orbital, Tyrant's Lament), relic instead of scoring
  (Minister of Antiquities), status-phase deal control (Minister of Policy).
- Hyper Metabolism vs other "ready a technology" effects: settled in T-0111 review fixes (pay or not a target).
- Frontend: `ObjectiveSpendForm` has no `planet_traits` branch for PAX Diversify Research (T-0108); no sprite for
  the Crown of Thalnos roll entry (T-0121).
- Support for the Throne vs VP lost to Absol agendas — user decision pending (T-0119).
- Builder debris in the repo root, never staged: `paxdump*.txt`, `tmp_pax_debug.py`, `own.patch` — delete after
  checking they are not needed (`tmp_cmd_scan*.py` belong to another session).
