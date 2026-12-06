# Night queue — PAX card batches (2026-12-05 → 06)

## Night 2026-12-07 (automated builder slots, DeepSeek)

Order (one ticket per slot, slots 00:50, 02:20, 03:50 Europe/Warsaw). Each slot: if any earlier ticket below is
not `review` or `done`, or its own ticket is already `in-progress`, stop immediately.

| # | Ticket | Owns (files) |
|---|---|---|
| 1 | T-0156 Proxima roll facts | `src/core/hooks/factions/bastion.py`, `galvanize.py`, battle view record, `frontend/src/domains/battle/ProximaVolley.tsx`, their tests |
| 2 | T-0126 PAX Absol heavy agendas | the agenda modules and test files named in the ticket |
| 3 | T-0119 PAX promissory notes | the promissory-note modules and test files named in the ticket |

Builders follow the rules above (batch files only, stage own hunks, never push). Morning: review in a fresh
session (`git status`, each `## Result`, then `reviewer`).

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

## Day session 2026-12-06 (Sonnet + free Beam / Savant, no DeepSeek)

| Ticket | Batch | State | Partial cards |
|---|---|---|---|
| T-0114 | Faction technologies review fixes (Sonnet `4d699126`) | done | — |
| T-0125 | Absol laws with control tokens, 12 laws (Sonnet `0c74064b`, Beam fixes `ec4376df`) | done | Search Warrant, Shared Research |
| T-0128 | Tyrant's Lament = ship, Plenary Orbital = space dock (Beam, 5 rounds, last `e988f5a8`) | done | (immunity clauses stay partial) |
| T-0129 | Dimensional Splicer exact per-hit targets (Beam, 4 rounds, last `1e820215`) | done | — |
| T-0116 | 8 PAX mechs + 3 breakthroughs (Sonnet rework `1ab6ae9f`, `d47fea17`, `b399f469`) | review — Savant review pending/see ticket | — (all 11 coded) |
| T-0130 | Incentive Program: top voter chooses score vs draw (Beam, `cbf34d96`) | review — no independent review yet | — |

Full non-engine suite after the session: 8579 passed, 112 skipped; `ruff check src tests` and `mypy src tests`
clean. `docs/PAX_COVERAGE.md`: 190 coded, 16 partial, 28 text-only (= T-0119 + T-0126).

## Still open

| Ticket | Batch | Note |
|---|---|---|
| T-0119 | Promissory notes (15) | big batch: DeepSeek or Sonnet, never Beam |
| T-0126 | Heavy Absol agendas: Emergency Session, Pax Magnifica, Absol-only (13) | big batch: DeepSeek or Sonnet; T-0125 done |
| (no ticket) | Tyrant's Lament / Plenary Orbital immunity points | see follow-ups |
| (no tickets) | Missing mechanics of the partial cards | see "Follow-ups found during the night" |

**T-0116 Beam attempt rejected (2026-12-06):** `98c3eee`, `d9c6161`, `d30230e` are thin — 7 cards still
partial, the 4 "coded" ones (Moll Terminus, The Sowing, The Reaping, Viper Hollow) have hardcoded numbers, an
`INVASION/END` ctx built with `getattr(..., "control_changes")`, a whole-board mech scan instead of the invaded
system, and no real-path tests, flows or R67 entries. Treat none of them as done. Rework from the ticket with a
stronger builder (DeepSeek or Sonnet) and review the four "coded" cards again. Same for T-0119 / T-0126: big
batches do not go to Beam; Beam is fine for small, precise tickets.

Model trial 2026-12-06: T-0114 fixes by Sonnet (`4d699126`) — Beam reviewer found 1 real should-fix (Splicer merge,
already flagged by Sonnet itself) + 1 false positive (Bioplasmosis vs the official-card ruling) + 2 nits; the night
DeepSeek commit had 13 findings. Savant: rulings report for T-0128 accurate, file:line throughout.

## Morning review plan (user decision 2026-12-05)

One Claude review (Sonnet is enough) only on the commits that build shared core mechanics used by many cards:
T-0113 (space dock treated as home), T-0112 (capture), T-0117 (PAX leader unlocks), T-0122 (top voter / notes in
vote order), T-0125 (law control tokens, once committed). Ask the user for the Claude usage % first.

## Fallback if DeepSeek hits its limit (user decision 2026-12-06)

Builders may run on Claude Sonnet (`claude-agent/sonnet`): one at a time, at most 1-2 batches, then stop and write
the handoff. Never Opus for builders. Used once on 2026-12-06 (T-0121 review fixes, `4d57839e`).

## User answers to the night readings (2026-12-06)

All curated readings from the `## Decisions for review` sections are accepted as built, except:
- **Lazax Gate Folding PAX (Winnu)**: extra infantry while the Custodians token is still on Mecatol Rex OR held by
  another player (i.e. the Winnu player does not hold it). Fix in the T-0114 review round
  (`docs/handoff/T-0114-review-fixes.md`).
- **Dimensional Splicer PAX (Creuss)**: "Assign these hits to your opponent's ships in that system" — the Creuss
  player assigns. Fix in the T-0114 review round.
- **Incentive Program (Absol, T-0122)**: the top voter chooses between scoring the objective (when able) and the
  action-card draw; no automatic scoring. Needs a fix ticket.
- **Public Execution (Absol)**: the elected player may vote (no Absol clause); our base asset text keeps the
  official voting ban for the base card. Accepted as built.
- **Luxarch Treatise**: the pre-activation is simply a second activation of the active system; the turn does not
  end. Accepted as built.
- **Support for the Throne vs Absol VP loss**: a plain VP loss, tokens untouched (T-0119).

## Follow-ups from 2026-12-06 day session

- T-0129 nits (after `1e82021`): Splicer passes `:damaged` for a hurt pick but a plain key (not `:undamaged`) for an
  undamaged one, so an "undamaged" pick accepts a damaged ship; the damaged/undamaged negative test should assert
  the target-check message, not a `plan_losses` error; the shield test is not a regression test.
- T-0128 (after `5743217`, blocker fixed, clean checkout green): regression tests still missing for the Plenary in
  Build Defenses / Construct Massive Cities (`_p_structures`), Experimental Battlestation firing from a Plenary, and
  Magen Defense Grid; the Sarween test parks the Plenary on a home planet; `winnu.py:91`, `reactions_tactical.py:138`,
  `arborec.py:290` keep official structure tuples.
- Tyrant's Lament full immunity (anomalies — user decision 3 in T-0128 —, action cards, own faction abilities and
  technologies) and Plenary Orbital "cannot be affected by opponent's action cards": needs per-unit immunity points.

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
- Support for the Throne vs VP lost to Absol agendas — decided 2026-12-06: plain VP loss, tokens untouched (T-0119).
- Builder debris in the repo root, never staged: `paxdump*.txt`, `tmp_pax_debug.py`, `own.patch` — delete after
  checking they are not needed (`tmp_cmd_scan*.py` belong to another session).
