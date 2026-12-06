---
id: T-0125
title: Absol law control tokens plus 12 Absol laws and voting changes
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game Absol laws can carry players' control tokens that are spent or read as the law says, and these 12
Absol laws work by their Absol text, while an official game is unchanged: Articles of War, Checks and Balances,
Committee Formation, Enforced Travel Ban, Executive Sanctions, Fleet Regulations, Nexus Sovereignty, Political
Censure, Representative Government, Search Warrant, Shared Research, Term Limits.

## Context

- Depends on T-0122. Read its `## Context` and `## Result`.
- **M3 law control tokens (new):** `decks.agenda_laws` stores only the outcome (`game_state.py:401-414`). Add state
  for control tokens on a law (owner + count), a spend action (offer for the player and the bot, `actor:` on the
  route, Activity) and the return rules. Gap reading: tokens come from the player's reinforcements and go back to
  them when spent or when the law leaves play.
- Cards (official id → Absol core): articles_war (3 tokens; mechs lose abilities; discard a token to ignore it for
  one tactical action — combo with PAX mechs T-0116); checks (token; the chosen card passes to a player lacking one;
  Against wipes objective tokens and shuffles scored secrets — official `agendas_laws.py:187,203` / `C_agendas.md:35`
  not inherited, but "every player" principle kept); committee (card + notes in vote order; may be discarded to
  choose the elected player); travel_ban (3 tokens; wormholes off; discard a token to ignore for a turn); sanctions
  (token; hand limit 5 for token holders vs 3 — official `agendas_laws.py:103` not inherited); regulations (token;
  fleet pool 5 vs 4); nexus (Mallice owner pays 1 influence so the active player ignores the law); censure (+1 VP,
  speaker goes to the top voter; no action cards, no speaker); rep_govt (planets vote 1 each, Mecatol 2, no extra
  votes); warrant (non-elected top voter puts a token; the owner's secrets are face up; token holder takes
  discards); shared_research (frontier / anomaly movement; Against tokens into anomaly systems); limits (control
  tokens track who may not be speaker).
- Combo (plan ch. 11): Dictate Policy (PAX secret, T-0109) with Absol laws — add the test here.
- Rules `docs/rules/R67.md` §67.8, `R51.md` (`:62`, `:69` need PAX notes); rulings `C_agendas.md`,
  `R_agenda_card.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only`.
- Kit `tests/pax_kit.py`; Activity; guard `tests/test_actor_guard.py` for any new route.

## Steps

1. M3 state + spend action + tests (`src/core/agenda_phase.py` / laws module, `src/api` thin route if needed).
2. `src/core/hooks/agendas_laws.py` (+ others) — `variant=` registrations.
3. `tests/test_pax_agendas_3.py` (new) — one `PaxCardCase` per card + the Dictate Policy combo.

## Done when

- The 12 cards `coded`; M3 has its own tests; official law tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_3.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_actor_guard.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push. A new route needs a server restart — note it in `## Result`.

## Out of scope

- Other Absol batches, frontend (a plain token display is a later UI ticket).

## Decisions for review

1. **Control tokens (M3) are bookkeeping on the law.** `decks.agenda_law_tokens = {law: {player: count}}`; a token
   comes from reinforcements and returns to its player when discarded or when the law leaves play (gap reading from
   the ticket; the engine has no per-player token supply). A spend exists only while the Absol text of the card is in
   play (`agenda_tally.card_variant_active`).
2. **"At any time" spends are a route and a bot action** (`POST /agenda/law-token/spend`, `law_token_spend`), because
   the engine has no window for them: Enforced Travel Ban (any time, active player ignores the law for their turn),
   Nexus Sovereignty (Mallice owner pays 1 influence), Articles of War (while a tactical action runs), Checks and
   Balances (on the holder's own strategy pick).
3. **Articles of War token** ignores the law for EVERY player during that tactical action ("ignore the effects of this
   law during that tactical action", not "for you"). The Absol text says "when any player activates a system", the
   short map text says "after"; the full text wins.
4. **Enforced Travel Ban token:** the full text says "at any time", the map text "when activating a system"; the full
   text wins, and any holder may use it for the active player's turn.
5. **Checks and Balances token** may be spent only on the holder's own pick and only while the holder has no
   strategy card ("does not currently have a strategy card").
6. **Checks and Balances "Against":** "control tokens from public objectives" = the scorers of every revealed public
   objective (`objectives.clear_public_scores`); the points stay and the objective may be scored again. Firmament
   tokens on scored secrets leave with those cards. Other `scored` records (custodians) are not objectives and stay.
7. **Committee Formation:** the "considered to have cast the most votes" owner is stored as
   `agenda.deemed_top_voter[outcome]`, used by every "most votes" read when nobody voted (e.g. Archived Secret's
   "other top voter"). The owner counts only for the outcome they chose.
8. **Executive Sanctions / Fleet Regulations numbers** (5/3, 5/4, draws, 2 tokens) come from the printed text
   (`card_amounts.law_*`; `mapText` repeats each number, so only `text1`/`text2` are read).
9. **Representative Government:** "votes equal to the number of planets exhausted" - every planet votes 1 even with 0
   influence, Mecatol Rex 1 more (card text), relic planets and ocean cards 1 each; Executive Order keeps its
   resources-as-votes reading. No additional votes from any source.
10. **Political Censure:** "cannot take or receive the speaker token" = a gift of it does not happen
    (`POINT_CANNOT_TAKE_SPEAKER`), no discard of the law. An elected speaker passes it to the other top voter for them.
11. **Term Limits** is an Absol-only card (id `absol_limits`, no official counterpart), so it has no official/PAX pair
    test. "Takes or receives the speaker token" fires on `SPEAKER_CHANGED`; the start-of-law speaker places a token.
12. **Multi-step cards fire their steps side by side** (one follow-up per giver, system or mech): a hook that is
    resolving is skipped by a nested fire of itself, so a chain inside one hook silently stops after step 1. Articles
    of War "any number of mechs" = one optional offer per mech in reinforcements.
13. **Nexus lookup fix (official card, found while testing):** `agendas_laws._nexus_positions` matched the tile name
    "wormhole nexus", but the tiles are "Mallice - Nexus" / "Mallice - Locked Nexus", so the official Nexus Sovereignty
    never found the nexus. It now matches names ending in " nexus". Official behaviour changes from "never blocks"
    to the card text - flag for review.
14. **Partial cards:** Search Warrant (taking a discarded secret has no discard hook) and Shared Research (one
    frontier window at a time; the frontier-token movement exception not read).

## Result

Status: review. Commit: see the report (local only, not pushed).

Changed files: `src/core/law_tokens.py` (new, M3 + spend), `src/core/hooks/agendas_pax_3.py` (new, 12 cards),
`src/core/{agenda_phase,agenda_tally,card_amounts,game_state,objectives,plots,rules_hooks,secret_objectives,strategy_phase}.py`,
`src/core/hooks/{__init__,agendas_laws}.py`, `src/api/{routers/agenda,schemas/setup,bot_http}.py`,
`src/engine/{actions,legal}.py`, `docs/rules/R51.md` (§51.10), tests `tests/test_pax_agendas_3.py` (new, 38 tests),
`tests/test_pax_literal_guard.py`, `tests/test_settle_label_classification.py`.

Fixes of the half-work: wrong id `limits` -> `absol_limits`; `card_amounts` read `mapText` (4 numbers);
`law_tokens.py` docstring named `assets/data`; Checks "Against" cleared plot tokens instead of public-objective
tokens; Articles/Nexus/Shared Research chains died on a nested fire; Checks token had no "no strategy card" check.

QA (all run in this session): `uv run pytest -q tests/test_pax_literal_guard.py tests/test_no_hardcoded_data_guard.py
tests/test_settle_label_classification.py tests/factions/test_flow_coverage.py tests/test_activity.py
tests/test_actor_guard.py tests/test_pax_agendas_3.py ...` green; full `uv run pytest -q -n auto --dist worksteal
--ignore=tests/engine`: 8519 passed, 112 skipped; `uv run ruff check src tests`: clean; `uv run mypy src tests`:
no issues (777 files).

Skipped: `uv run python -m src.audit.pax_coverage --write` (the orchestrator regenerates `docs/PAX_COVERAGE.md`);
`tests/engine` (slow, untouched), frontend (out of scope).

Open: a new route needs a server restart. The Activity feed shows the spend through the existing ability note;
a dedicated `describeActivity.tsx` line and a token display are the later UI ticket.

### Review fixes

- `src/core/card_amounts.py`: Fleet Regulations' "Against" count (2 command tokens) now parsed from
  card text (`law_command_tokens`, plus aliases); `src/core/hooks/agendas_pax_3.py` uses it.
- `src/engine/legal.py`: Nexus spend builds payment from ready influence planets plus trade goods
  (so a player with 0 ready influence but ≥1 TG is offered an accepted spend); uses `card_amounts`.
- `src/core/law_tokens.py`: `_MALLICE` reuses `core.nexus.ACTIVE_PLANET_ID`.
- `src/core/game_state.py`: comment "Committee Formation".
- `src/core/hooks/agendas_laws.py`: Nexus lookup matches exactly "Mallice - Nexus" / "Mallice - Locked Nexus".
- `tests/test_pax_agendas_3.py`: added `test_nexus_sovereignty_spend_accepted_with_trade_goods_only`.
- `tests/test_pax_literal_guard.py`: updated counts for the two new literal reads.