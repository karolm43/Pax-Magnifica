---
id: T-0782
title: Predictive Intelligence adds votes only to ordinary votes - never the only vote source
status: done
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

## In scope (Attempt 2, orchestrator extension)

- `src/engine/legal.py`
- `src/api/web_agenda.py`
- `tests/rulings_general/test_rulings_agenda_phase.py`
- `tests/engine/test_legal_no_additional_votes.py`
- Frontend remains out of scope (visual e2e active; no frontend edits).

## Result

### Changed files

- `docs/rules/R57.md` — PI official (57.8) and PAX (57.9) clauses record: additional votes require at least one ordinary vote (planets + trade goods; user decision 2026-12-19; F_hacan Gila ruling by analogy); PI is never the only vote source and is not in `base_votes` for `agenda.vote_modifier`.
- `docs/rules/R55.md` — PAX PI note (55.10) records the same ordinary-vote requirement.
- `src/core/agenda_phase.py` — `votes_cast` computes `base = planets + trade_goods`, passes that (without PI) as `base_votes` to `extra_votes`, adds PI only when `base > 0`; `cast_vote` raises `"Predictive Intelligence adds votes only to votes you cast - abstain instead."` when `use_predictive` has ordinary base <= 0. `max_votes` / `_own_max_votes` / `abstain` / `counted_voters` unchanged.
- `tests/test_pax_tech_generic_b.py` — old-behaviour tests updated to cast one ordinary vote (Wellon, 2 influence): `test_pax_generic_technology_window[pi]` (`_pi_act`/`_pi_case`, now 5 official / 4 PAX), `test_pax_predictive_votes_are_structures_and_ready_on_a_win`, `test_pax_predictive_stays_exhausted_on_a_losing_outcome` (plus `jeolir` for p2's winning vote). Added `test_predictive_intelligence_cannot_be_the_only_vote_source` (official + PAX: `votes_cast` returns 0 and `cast_vote` raises) and `test_predictive_intelligence_adds_votes_on_top_of_an_ordinary_vote` (official + PAX: 2 + 3 / 2 + 2).
- `tests/test_pax_gate_notes_relics_agendas.py` — `test_official_cast_vote_still_adds_the_predictive_votes` gives p1 Wellon and closes with `2 + PREDICTIVE_VOTES`.
- `tests/test_technologies_review.py` — checked lines 120-159 only; all three PI tests already cast an ordinary planet vote, no change needed.

### Anti-vacuity

Temporarily reverted both Step 2 hunks in `src/core/agenda_phase.py` and ran
`uv run pytest -q tests/test_pax_tech_generic_b.py -k "cannot_be_the_only_vote_source or adds_votes_on_top_of_an_ordinary_vote"`:

- FAIL `test_predictive_intelligence_cannot_be_the_only_vote_source[official]` at `tests/test_pax_tech_generic_b.py:1120`: `assert 3 == 0` (`votes_cast` added PI on an empty base).
- FAIL `test_predictive_intelligence_cannot_be_the_only_vote_source[pax]` at the same line: `assert 2 == 0`.
- PASS 2 — `test_predictive_intelligence_adds_votes_on_top_of_an_ordinary_vote[official/pax]` stays green on old code (regression guard for existing one-planet + PI behaviour, not the fix).
- Restored Step 2: `4 passed in 2.10s`.

### QA

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py tests/test_technologies_review.py tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_ruling_coverage.py` — 208 passed.
- `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py` (with the two files above) — 51 passed, 1 failed: `test_payload_extra_votes_base_includes_ready_predictive_votes` (`tests/rulings_general/test_rulings_agenda_phase.py:220`) still casts PI alone; that test came from T-0772 (a15f9fa5) and is outside this ticket's file list (see Follow-ups).
- `uv run pytest -q -n 4 -k "agenda or vote or predictive" tests --ignore=tests/engine` — 1347 passed, 1 failed: the same out-of-scope `test_payload_extra_votes_base_includes_ready_predictive_votes`.
- `uv run ruff check src/core/agenda_phase.py tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py` — no issues.
- `uv run mypy src/core/agenda_phase.py tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py` — no issues.
- `uv run pytest -q tests/engine/test_legal_no_additional_votes.py tests/engine/test_legal_pax_political_secret.py` — 3 passed. Other `tests/engine/test_legal*.py` files were started serially but stopped after 68 passing tests (slow suite, active e2e); no failure observed before stopping. See follow-up 3 for `src/engine/legal.py`.

### Follow-ups (out of scope, not edited)

1. `tests/rulings_general/test_rulings_agenda_phase.py:195-222` (T-0772): `test_payload_extra_votes_base_includes_ready_predictive_votes` still asserts the old base `ready + Predictive + TG` and casts `cast_vote(..., [], use_predictive=True)`. It is the single red test in the QA selection and needs the director to update it together with web_agenda/agendaView; if the `-k` selection must be green before review, that file needs a follow-up ticket.
2. `src/api/web_agenda.py:218-225` `extra_base` still includes `predictive_votes` (now stale vs core `base_votes` = planets + TG); `frontend/src/domains/agenda/agendaView.ts` `availableBallotVotes` adds `predictive.votes` when `available == 0`, and `ballotVotes` lets `usePredictive` alone make the base positive. Frontend toggle/payload must stop offering PI without ordinary votes (director follow-up, not edited here per ticket).
3. `src/engine/legal.py:752-758`: `_votes` appends `(every_legal, True, 0)` whenever PI is ready, even with `every_legal == []` and `tg == 0`, so the bot legal-move generator now emits an `AgendaVote` that `cast_vote` refuses. Guard it on ordinary votes existing (`every_legal` or `tg > 0`) in a bot ticket; not edited here.

### Attempt 2

Follow-ups 1-3 from Attempt 1 are fixed here; no red tests remain in this ticket's QA.

#### Changed files (Attempt 2)

- `src/core/agenda_phase.py` — added the shared core rule helpers `ordinary_vote_base(sources, planets, trade_goods)` and `predictive_votes_allowed(ordinary)`; `votes_cast` and `cast_vote` use them (Step 2 behaviour unchanged from Attempt 1), and `web_agenda.py` / `legal.py` call the same helpers instead of duplicating the rule.
- `src/engine/legal.py` — `_votes` now builds `sources = agenda_phase.vote_sources(...)` and offers the PI candidate only when `agenda_phase.predictive_votes_allowed(agenda_phase.ordinary_vote_base(sources, every_legal, tg))`; with no planets it spends the available trade goods (`0 if every_legal else tg`) so the PI+TG ballot is legal, and a PI-only voter gets no PI `AgendaVote` candidate.
- `src/api/web_agenda.py` — `extra_base` is `ready + trade_goods_votes` and adds `predictive_votes` only when `predictive_ready` and `agenda_phase.predictive_votes_allowed(extra_base)`, consistent with `votes_cast`.
- `tests/rulings_general/test_rulings_agenda_phase.py` — renamed the T-0772 test to `test_payload_extra_votes_base_ignores_predictive_without_ordinary_votes`; docstring cites user decision 2026-12-19 / R57 / F_hacan Gila; asserts `extra == 0`, `extraIfVoting == extra_votes(..., base_votes=0) == 0`, and `cast_vote(..., [], use_predictive=True)` raises `only to votes you cast`.
- `tests/engine/test_legal_no_additional_votes.py` — added `test_bot_never_offers_predictive_votes_without_an_ordinary_vote` (PAX PI ready with a structure, all p1 planets exhausted, no trade goods: an abstain move exists and no `AgendaVote` carries `use_predictive`).
- `tests/test_web_agenda*.py` — none exist in the repo; payload coverage lives in `tests/rulings_general/test_rulings_agenda_phase.py` etc.

#### Anti-vacuity (Attempt 2)

Temporarily reverted only the `legal.py` guard and the `web_agenda.py` `extra_base` hunk, then:

- `uv run pytest -q tests/engine/test_legal_no_additional_votes.py -k "without_an_ordinary_vote"` — FAIL `test_bot_never_offers_predictive_votes_without_an_ordinary_vote` at `tests/engine/test_legal_no_additional_votes.py:70`: `assert not True` (`any(use_predictive)` true on the old generator).
- `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py -k "ignores_predictive_without_ordinary"` — FAIL `test_payload_extra_votes_base_ignores_predictive_without_ordinary_votes` at `tests/rulings_general/test_rulings_agenda_phase.py:217`: `assert 3 == 0` (`extraIfVoting` counted PI as base).
- Restored both hunks: full QA selection green (236 passed); `ruff` and `mypy` clean.

#### QA (Attempt 2, serial)

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py tests/test_technologies_review.py tests/rulings_general/test_rulings_agenda_phase.py tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_ruling_coverage.py tests/engine/test_legal_no_additional_votes.py` — 236 passed.
- `uv run ruff check src/core/agenda_phase.py src/engine/legal.py src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py tests/engine/test_legal_no_additional_votes.py tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py` — no issues.
- `uv run mypy src/core/agenda_phase.py src/engine/legal.py src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py tests/engine/test_legal_no_additional_votes.py` — no issues.
- Full `-n auto` / e2e not run (active visual e2e; QA run serially as instructed).

#### Frontend follow-up (not edited: visual e2e active; Vite hot-reload)

Frontend computes PI votes itself, not only from server fields. Exact needed changes for the director's frontend ticket:

- `frontend/src/domains/agenda/agendaView.ts:178-179` (`ballotVotes`): compute ordinary votes first and allow PI only on top of them:
  `const ordinary = influence + tgSpent;`
  `const predictive = usePredictive && voter.predictive.ready && ordinary > 0 ? voter.predictive.votes : 0;`
  `const base = ordinary + predictive;`
- `frontend/src/domains/agenda/agendaView.ts:187-194` (`availableBallotVotes`): compute `const ordinary = voter.available + tgMax;` and add PI only when `voter.predictive.ready && ordinary > 0`, returning `ordinary + (voter.extraIfVoting ?? voter.extra) + (ordinary > 0 && voter.predictive.ready ? voter.predictive.votes : 0)`.
- `frontend/src/domains/agenda/agendaView.ts:73-75` (`possibleVotes`): also reads `predictive.ready` without an ordinary vote; gate the PI seats on the voter having ordinary seats (`voter.available > 0` or `realVotes(agenda, id) > 0`), otherwise a PI-only voter shows phantom possible seats.
- `frontend/src/domains/agenda/VoteStep.tsx:105` (`predictiveVotes`, sent as `use_predictive` at line 247) and `:219` (`ToggleChip disabled`): require an ordinary ballot vote (`picked.length > 0 || tgSpent > 0` / selected planet influence + tgSpent > 0) before enabling/sending PI; otherwise an unconditional extra vote could make `votes > 0` while the server refuses PI with ordinary base 0. Also clear `usePredictive` when the ordinary base becomes 0.
- `frontend/src/domains/agenda/agendaView.test.ts:244-251` asserts the old `ballotVotes(v, [], true, 0) === 6` PI-alone result; update it to expect `0` and add an ordinary+PI case (e.g. `ballotVotes(v, ["mr"], true, 0) === 6 + 3 + 3`), plus assert `availableBallotVotes` ignores PI when `available + tgMax == 0`.

### Attempt 3

Combined review findings fixed; status stays `review`.

#### Changed files (Attempt 3)

- `src/api/web_agenda.py` — `extra_base` is now exactly the core ordinary base: `agenda_phase.ordinary_vote_base(sources, list(sources.planets), sources.trade_goods + sources.commodities)` where `sources = agenda_phase.vote_sources(state, registry, pid)`. This includes commodities-as-votes (Executive Order + a commodity lender) and never adds PI; the `predictive_votes_allowed` call was removed there (the helper is still used by core/legal).
- `src/engine/legal.py` — `_votes` reuses the `rows` already built (`influence_by_planet` / `planet_votes = sum(...)`) instead of re-calling `vote_sources`; the PI candidate checks `agenda_phase.predictive_votes_allowed(planet_votes + tg)` and spends `0 if planet_votes > 0 else tg`, so a 0-influence ocean row rides on trade goods. Also guarded the planet-only candidates on `planet_votes > 0` so a 0-influence row never produces a zero-vote `AgendaVote`.
- `tests/test_pax_tech_generic_b.py` — added `test_predictive_intelligence_adds_votes_on_top_of_executive_trade_goods` (official + PAX): Executive Order, no ready planets, TG 2, `cast_vote(..., [], use_predictive=True, trade_goods=2)` accepted, votes `2 + 3` / `2 + 2`, TG spent to 0.
- `tests/rulings_general/test_rulings_agenda_phase.py` — added `test_payload_extra_base_includes_commodities_as_votes` (Keleres/Xander, commodities 2, no TG/planets, Executive Order, Archon conditional extra): `commoditiesVotes == 2` and `extraIfVoting == 3`, proving the ordinary base includes commodities-as-votes.
- `tests/engine/test_legal_no_additional_votes.py` — added `test_bot_offers_predictive_votes_on_top_of_executive_trade_goods` (PAX, PI ready via 1 structure, planets exhausted, 0-influence ocean row, TG 2, Executive Order p1): a PI `AgendaVote` exists with `trade_goods == 2` and `cast_vote` accepts it.
- No frontend files edited; frontend follow-up from Attempt 2 stands unchanged.

#### Anti-vacuity (Attempt 3)

- Reverted the `legal.py` TG ternary (`0 if planet_votes > 0 else tg` -> `0 if every_legal else tg`): `uv run pytest -q tests/engine/test_legal_no_additional_votes.py -k "on_top_of_executive_trade_goods"` FAIL `test_bot_offers_predictive_votes_on_top_of_executive_trade_goods` at `tests/engine/test_legal_no_additional_votes.py:110` (`assert all(move.trade_goods == tg for move in pi_moves)` -> `assert False`).
- Reverted the `web_agenda.py` `extra_base` hunk (back to `ready + trade_goods_votes` + PI): `uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py -k "includes_commodities_as_votes"` FAIL `test_payload_extra_base_includes_commodities_as_votes` at `tests/rulings_general/test_rulings_agenda_phase.py:367`: `assert 0 == 3`.
- Restored both hunks: full QA selection 240 passed; `ruff` and `mypy` clean.

#### QA (Attempt 3, serial)

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py tests/test_technologies_review.py tests/rulings_general/test_rulings_agenda_phase.py tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_ruling_coverage.py tests/engine/test_legal_no_additional_votes.py` — 240 passed.
- `tests/test_web_agenda*.py` — none exist in the repo (payload coverage in `test_rulings_agenda_phase.py` etc.).
- `uv run ruff check src/core/agenda_phase.py src/engine/legal.py src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py tests/engine/test_legal_no_additional_votes.py tests/test_pax_tech_generic_b.py tests/test_pax_gate_notes_relics_agendas.py` — no issues.
- `uv run mypy src/core/agenda_phase.py src/engine/legal.py src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py tests/engine/test_legal_no_additional_votes.py` — no issues.
- Full `-n auto` / e2e not run (active visual e2e; QA run serially as instructed).
