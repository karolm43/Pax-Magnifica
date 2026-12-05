---
id: T-0118
title: Code 11 PAX leaders (Creuss, Mentak, Muaat, Winnu, Sardakk N'orr, Argent)
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game these 11 Black Spectrum leaders work by their PAX text, offers popping up for the player and the
bot, while an official game is unchanged: Creuss agent Emissary Taivra and commander Sai Seravus, Mentak agent
Suffi An, commander S'ula Mentarion and hero Ipswitch, Loose Cannon, Muaat commander Magmus, Winnu commander
Rickar Rickani and hero Mathis Mathinus, Sardakk N'orr agent T'ro and hero Sh'val, Harbinger, Argent commander
Trrakan Aun Zulok.

## Context

- Depends on T-0117 (PAX unlocks, incl. the Muaat and Creuss predicates). Read its `## Context` and `## Result`.
- Cards: bsp_ghostagent, bsp_ghostcommander, bsp_mentakagent, bsp_mentakcommander, bsp_mentakhero,
  bsp_muaatcommander, bsp_winnucommander, bsp_winnuhero, bsp_sardakkagent, bsp_sardakkhero, bsp_argentcommander.
  Text `assets/data/leaders/black_spectrum.json` vs `pok.json`.
- Rulings report (2026-12-05), reuse per card (`src/core/hooks/factions/`): ghostagent `ghost.py:612-626`,
  `board_graph.py:257` (per-wormhole-type include/exclude in the active system); ghostcommander `ghost.py:734-750`
  (+ flagship passage ban; fighter per non-fighter ship through a wormhole); mentakagent `mentak.py:472-489`
  (+ optional explore); mentakcommander `mentak.py:512-521` (+ 1 action card); mentakhero `mentak.py:572-577,
  692-742` (+ opponent cannot resolve ship-moving abilities); muaatcommander `muaat.py:510-520` (+ war-sun capacity
  per war sun/flagship/supernova); winnucommander `winnu.py:487-506` (+ flagship +2 vs the Custodians holder);
  winnuhero `winnu.py:524-541` (inverted: after a secondary, purge to perform the primary); sardakkagent
  `sardakk.py:304-345` (+ alternative: remove infantry = fleet tokens to remove command tokens); sardakkhero
  `sardakk.py:528-535` (+ others cannot play action cards; 1 hit per ship removed); argentcommander
  `argent.py:453-471` (+ units in systems with your command tokens adjacent to the active system may roll unit
  abilities). Note: PAX Plasma Scoring has the same text as Trrakan (`F_argent.md:44-48`) — share one engine path
  with T-0110's work.
- Rules `docs/rules/R67.md` §67.8, `R61.md`; rulings `R_leaders.md`, `F_creuss.md`, `F_mentak.md`, `F_muaat.md`,
  `F_winnu.md`, `F_norr.md`, `F_argent.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's fallbacks: ghostcommander capacity checked, fighters one at a time (`F_creuss.md:84-86`);
  mentakcommander opponent chooses the note, not a transaction (`F_mentak.md:60-61`); winnucommander +2 only once
  (`F_winnu.md:46-47`); sardakkhero several defenders (`F_norr.md:55-58`). A card with no reasonable analogue stays
  `text-only`.
- Kit `tests/pax_kit.py`; Activity; flows `tests/factions/test_flows_<faction>.py`.

## Steps

1. Faction hooks — PAX registrations for the 11 leaders.
2. `tests/test_pax_leaders_b.py` (new) — one `PaxCardCase` per leader; flows.
3. R62 / R67 PAX entries where needed.

## Done when

- The 11 leaders `coded`; official leader tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/factions -k "ghost or creuss or mentak or muaat or winnu or sardakk or argent" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117 (shared faction files: leave files with foreign hunks uncommitted, list them). Never push.

## Out of scope

- T-0117 leaders, faction techs, mechs, frontend.

## Decisions for review
