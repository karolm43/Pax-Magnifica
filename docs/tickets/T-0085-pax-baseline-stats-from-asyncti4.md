---
id: T-0085
title: Baseline stats of the official cards PAX replaces, from the AsyncTI4 export
status: done
owner: builder
scope: docs
created: 2026-12-05
---

## Goal

Before we judge whether a PAX card is too strong, we know how the official card it replaces actually performs in
real games. The user reads one table: for each replaced official card, how often players end with it and how often
those players win, against the baseline. This is input for the PAX strength scan (handoff step 0), not a verdict.

## Context

- Data: `data.local/asyncti4/statistics.json` (229 MB, git-ignored, AsyncTI4 export, 27 524 games). Structure and
  usable subsets: `docs/plans/bot-ti4-plan.md` Â§4 (lines ~76-145). Final state only: per player faction, VP, scored
  objectives, technologies, relics, leaders, winner. **No** action cards, votes or agenda history.
- Subset: pure Thunder's Edge, 6 players, 10 VP, one winner (4930 games), as in `docs/plans/pax-balans-plan.md` Â§2.
  No Absol subset: user 2026-12-05 â€” the buffs come mainly from Black Spectrum, not Absol. Prioritise the
  official cards that a **Black Spectrum (B)** card replaces (`pax-karty.md` legend: O/A/B); cards replaced by
  Absol (A) go in a separate, shorter table.
- Which official cards PAX replaces: `docs/plans/pax-karty.md` and `assets/config/pax.json`.
- Baseline win rate in a 6-player game is 1/6 (16.7 %).
- Never load the file whole into an agent context. Stream or load it in a Python script.

## Steps

1. Write a one-off analysis script **outside the repo**, in a temp directory (it is not committed). Run it with
   `uv run python <script>`; pass `encoding="utf-8"` when reading.
2. For every replaced official card the data can see (technologies, public/secret objectives, relics, leaders if
   present), compute on the TE subset: n players/games where it was available, % of players who ended with it
   (scored it, for objectives: % scored after it was revealed), win rate of those players, and the delta vs 16.7 %.
   Mark rows with n < 100 as low-sample.
3. Write `docs/plans/pax-baseline-stats.md` (English): a short method paragraph (subset, filters, caveats:
   correlation not causation, faction starting techs inflate ownership, objectives revealed late look harder),
   then one table per card type sorted by win-rate delta, then a line listing replaced cards the data cannot see
   (action cards, agendas, PNs ...).
4. Append a link to the new file in `docs/plans/pax-balans-plan.md` Â§2 (one line, no other edits).

## Done when

- `docs/plans/pax-baseline-stats.md` exists with the tables, sample sizes and caveats.
- Numbers for Dacxive Animators, Infantry II, Space Dock II ownership roughly match `pax-balans-plan.md` Â§2
  (3.8 %, 5.0 %, 5.1 %) â€” this is the sanity check; report any mismatch instead of hiding it.
- No file under `src/`, `tests/`, `frontend/` or `scripts/` changes; the script is not in the repo.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git status --short
```

## Out of scope

- Any verdict on PAX cards, any change to `assets/`, `src/`, `docs/rules/*`, `docs/ANIMATIONS_PLAN.md`.
- Committing the script or the data file.

## Result

**Changed files**
- `docs/plans/pax-baseline-stats.md` â€” new: method, B tables (46 technologies, 27 public objectives, 18 secret
  objectives, 2 relics), A table (14 relics, Shard counted once), what the data cannot see.
- `docs/plans/pax-balans-plan.md` â€” one link line in Â§2, no other edits.
- This ticket.

**Analysis script** â€” one-off, outside the repo: `%TEMP%\pax_stats\analyze.py` (`uv run python`), never committed.
A second temp script re-read the finished markdown and recomputed every row: 107 rows checked, 0 mismatches, no
expected card missing.

**Subset reproduced** â€” the "pure TE" 4930 games are: completed, PoK, `Thunder's Edge` in modes, mode set only
`Normal` and/or `TIGL` (no `No Support Swap` etc.), no Absol/Discordant Stars/Franken/Homebrew, 6 players, 10 VP,
one winner â†’ 4930 games, 29 580 player-games.

**Sanity check (Done when)** â€” Dacxive Animators 3.8 %, Infantry II 5.0 %, Space Dock II 5.1 % â€” all three match
`pax-balans-plan.md` Â§2 exactly. Also the other five rarest techs in that table match (6.1, 6.8, 7.3, 8.2, 8.5).

**QA**
- `uv run pytest -q tests/test_tickets.py` â†’ 3 passed in 0.23 s.
- `git status --short` â†’ from me only `docs/plans/pax-balans-plan.md` (M), `docs/plans/pax-baseline-stats.md` (??),
  `docs/tickets/T-0085-...md` (??). The other listed changes (`docs/ANIMATIONS_PLAN.md`, T-0084 ticket,
  `frontend/src/domains/*`, `src/api/lobby_draft.py`, `tests/test_network_game.py`) belong to the parallel T-0084
  builder and were not touched by me.

**Skipped** â€” none. Per the scope change, the Absol 113-game subset was not computed and is not in the doc.

**Open questions** â€” none blocking. Note for review: two faction technologies show ~94 % ownership inside their
faction (Advanced Carrier II, Prototype War Sun II), i.e. they behave like starting technologies in TE; the doc
flags this as a caveat rather than a data error.
