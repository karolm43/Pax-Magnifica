---
id: T-0782
title: Predictive Intelligence adds votes only to ordinary votes - never the only vote source
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A player with no ordinary votes (no ready planets, no trade goods / commodities usable as votes) cannot vote with
Predictive Intelligence alone - official (+3) or PAX (+1 per structure). They abstain; in PAX they are "unable
to vote" exactly as today. A player who casts at least one ordinary vote can still add PI votes.

## Context

- User decision 2026-12-19 (Polish session), on the `rulings` check: PI is "additional votes", like Hacan Gila;
  it is not a vote source by itself.
  - PI text: official "When you cast votes during the agenda phase, you may cast 3 additional votes"
    (`assets/data/technologies/pok.json:346`); PAX 1.1 `bsp_pi` "... cast 1 additional vote for each of your
    structures" (`assets/data/technologies/black_spectrum.json:61-70`).
  - Same trigger + ruling for Gila: "If the Hacan player abstains or otherwise casts zero votes, they cannot cast
    additional votes" (`docs/rules_tirules/F_hacan.md:49`); additional votes tie to "other votes cast by that
    player" (`docs/rules_tirules/R_agenda_phase.md:34-35`).
  - No ruling names PI with zero planets - this is the user's decision, record it in R57.
- Already correct, do not change: `max_votes` / `_own_max_votes` / `abstain` / `counted_voters`
  (`src/core/agenda_phase.py:912-918, 1117-1130, 1153-1162, ~1327`) ignore PI (PAX Absol 8.14b / 8.16a,
  `docs/rules_pax/R_absol_rules.md:32-38`).
- The bug: `cast_vote` accepts PI as the only source - `votes_cast` adds PI before the base check
  (`agenda_phase.py:902-909`) and `cast_vote` only rejects `votes <= 0` (`:1068-1073`). Also `votes_cast`
  feeds PI into `base_votes` for the vote modifiers (`:907-908`), so PI alone also unlocks Zeal / Gila / Archon /
  Shard. Base = planets + trade goods (+ commodities where allowed) only.
- Tests that encode the old behaviour and must change (name each in `## Result`):
  `tests/test_pax_tech_generic_b.py:282-284, 1066-1068, 1085-1087`,
  `tests/test_pax_gate_notes_relics_agendas.py:383-394`; also check `tests/test_technologies_review.py:120-159`.
- Rules docs: `docs/rules/R57.md:23` (official PI) and `:34` (PAX PI), `docs/rules/R55.md:50` - add "requires at
  least one ordinary vote (user decision 2026-12-19; F_hacan Gila ruling by analogy)".
- Frontend: the ballot toggle for PI should not count PI without ordinary votes; the payload already exposes
  `predictive.ready` (`src/api/web_agenda.py:213-216`). Check `frontend/src/domains/agenda/agendaView.ts:175`
  (`available + extra + predictive`) - if it shows PI votes with `available == 0`, note it in `## Result` as a
  follow-up for the director (no frontend edit here).

## Steps

1. `docs/rules/R57.md`, `docs/rules/R55.md` - the rule line from Context.
2. `src/core/agenda_phase.py` - `votes_cast`: compute the ordinary base (planets + trade goods), use it as
   `base_votes` for `extra_votes`, add PI only when base > 0; `cast_vote` with base 0 and `use_predictive=True`
   raises "Predictive Intelligence adds votes only to votes you cast - abstain instead." (or reuses the
   existing zero-votes message).
3. The tests listed in Context - update to cast at least one ordinary vote; add: PI only, zero planets ->
   `cast_vote` raises (official and PAX); one planet + PI -> planet + PI votes.

## Done when

- The new tests fail with Step 2 reverted and pass with it (anti-vacuity in `## Result`).
- Agenda, PI and PAX Absol unable-voter tests stay green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py tests/test_technologies_review.py tests/rulings_general/test_rulings_pax_absol_rules.py
uv run pytest -q -n auto -k "agenda or vote or predictive" tests --ignore=tests/engine
uv run pytest -q tests/test_ruling_coverage.py
uv run ruff check src/core/agenda_phase.py
uv run mypy src/core/agenda_phase.py
```

## Out of scope

- `max_votes` / `abstain` / `counted_voters` (correct), `web_agenda.py` (T-0772), frontend.
