# Night queue — PAX card batches (2026-12-05)

The orchestrator session stays up overnight (user decision 2026-12-05) and dispatches builders itself; no
scheduled slots. Two lanes run in parallel, each strictly serial inside. Only `owner: builder` tickets.

Per batch (user decisions 2026-12-05): rulings report is in the ticket `## Context`; one `PaxCardCase` per card;
during the batch only the batch test file + touched module tests; once at the end: full non-engine suite, `ruff`,
`mypy`, `uv run python -m src.audit.pax_coverage --write`. Gap policy: text silent ⇒ closest official rule /
ruling, recorded in the ticket's `## Decisions for review` for the user's morning review. A card with no
reasonable analogue stays `text-only` (explained in `## Result`); the batch goes on. Green ⇒ the builder commits
**only the batch's files** locally (not `docs/PAX_COVERAGE.md`; the orchestrator regenerates it), **never push**.
A file holding another lane's uncommitted hunks stays uncommitted and is listed in `## Result`.
**Better (orchestrator decision 2026-12-06): stage only your own hunks of a shared file** — `git diff <file> >
own.patch`, delete the foreign hunks from the patch, `git apply --cached own.patch`, check `git diff --cached
<file>`. Every commit must pass its own guards on a clean checkout (`tests/test_pax_literal_guard.py`,
`tests/factions/test_flow_coverage.py`).
**A card with any un-automated clause is declared `partial`, never `coded`** (mechanism added by the T-0110
follow-up); the user plays PAX only when every card fully works.

Lessons from the first reviews (apply in every batch): (1) each card's PAX rule goes into a `docs/rules/R<NN>.md`
entry, not only into the ticket; (2) a `PaxCardCase` drives the real effect path (dice rolled, units moved, VP
scored), not hook return values; (3) an offer is shown only when it has a legal answer (affordability, targets);
(4) no copied helpers — payment, unit sets, source ids come from their central module; (5) check
`docs/rules_tirules/R_elimination.md`, `R_neutral_units.md`, `R_coexistence.md` for "another player", "home
system" and "controlled planet" readings; (6) register every PAX hook with the entry's real source (`absol` or
`black_spectrum`, read from the replaced-by value — never assumed), and test that each clause actually fires;
(7) PaxCardCases for player-usable cards pass `mechanisms` so playability and bot-legal-moves are exercised;
(8) no Activity fact streams for bulk status-phase readying.

## Lane O — objectives, cards, leaders, notes

| # | Ticket | Batch | Cards |
|---|---|---|---:|
| 1 | T-0108 | Public objectives | 16 |
| 2 | T-0109 | Secret objectives | 18 |
| 3 | T-0115 | Action cards + plot cards | 13 |
| 4 | T-0117 | Leader unlocks + leaders A (L1Z1X, Sol, Yin, Letnev, Arborec, Xxcha) | 11 |
| 5 | T-0118 | Leaders B (Creuss, Mentak, Muaat, Winnu, Sardakk, Argent) | 11 |
| 6 | T-0119 | Promissory notes | 15 |
| 7 | T-0121 | Relics B: Shard copies, heavy and new relics (after T-0120) | 14 |

## Lane T — technologies and units

| # | Ticket | Batch | Cards |
|---|---|---|---:|
| 1 | T-0110 | Generic technologies: passives and combat windows | 10 |
| 2 | T-0113 | Space docks count as home + dock and ship upgrades | 7 |
| 3 | T-0112 | Capture mechanics + Infantry II family, Self-Assembly, Salvage, Seethe | 7 |
| 4 | T-0111 | Generic technologies: exhaust / ACTION windows | 9 |
| 5 | T-0114 | Faction technologies | 14 |
| 6 | T-0116 | Mechs + breakthroughs | 11 |
| 7 | T-0120 | Exploration + relics A | 16 |

## Lane A — Absol agendas (taken by whichever lane finishes first; serial inside)

| # | Ticket | Batch | Cards |
|---|---|---|---:|
| 1 | T-0122 | Agenda mechanics (top voter, exhaust SC, notes in vote order) + batch 0 | 10 |
| 2 | T-0123 | Directives and revotes | 12 |
| 3 | T-0124 | Ministers, Crisis Pact, Arbiter, Political Secret | 11 |
| 4 | T-0125 | Law control tokens + laws and voting changes | 12 |
| 5 | T-0126 | Heavy cards: Emergency Session, Pax Magnifica, Absol-only | 13 |

## Morning review plan (user decision 2026-12-05)

Night reviews stay on DeepSeek (`reviewer`). In the morning, with a fresh Claude window, run ONE Claude review
(Sonnet is enough, cheaper than Opus) only on the commits that build shared core mechanics used by many cards:
T-0113 (space dock treated as home), T-0112 (capture), T-0117 (PAX leader unlocks), T-0122 (top voter / notes in
vote order), T-0125 (law control tokens). Focus: official game unchanged, central points respected, rulings in
`docs/rules_tirules/`. Ask the user for the Claude usage % first.

## Fallback if DeepSeek hits its limit (user decision 2026-12-06)

Builders may run on Claude Sonnet: one at a time, at most 1-2 batches (usage was below 40 % at ~midnight), then
stop and write the handoff. Never Opus for builders.

## Follow-ups found during the night

- `partial` cards to finish later: Graviton Laser System — PLANETARY SHIELD units gain SUSTAIN DAMAGE (needs a
  hit-assignment model for structures in a system); Prototype War Sun II (hit to an undamaged war sun); Claire
  Gibson (land infantry along the path); Confusing Legal Text (proponent/dissenter override); Assail (flagship
  ability copy); Enervate (one borrowed action per reveal); Swords to Plowshares (multi-system exploration — T-0120);
  Integrated Economy (production placement field); X-89 Bacterial Weapon ("would be destroyed" step).
- Hyper Metabolism: Acropolis / Super Dreadnought II ready effects cannot pay its 2 influence.

- Frontend: `ObjectiveSpendForm` has no `planet_traits` branch for PAX Diversify Research (T-0108) — logic ticket, then design.
