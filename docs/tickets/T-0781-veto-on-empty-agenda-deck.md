---
id: T-0781
title: Veto, Quash and Political Favor stay playable when the agenda deck is empty
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Late in the game, when the agenda deck has run out, a player can still play Veto (or Xxcha Quash / Political
Favor): the agenda is discarded first, the discard pile is shuffled into a new deck and the top card is
revealed. If the discarded agenda was the only card, the same agenda comes back (user decision 2026-12-19).

## Context

- Source: director audit 2026-12-19 (`agenda_phase.py` finding 4), `rulings` check: CODE BUG.
  - Deck rule: `docs/rules_tirules/R_component_limitations.md:20` ("When a deck is depleted, players shuffle
    the deck's discard pile ... to create a new deck"; purged cards excluded `:29`).
  - Card order: Veto "Discard that agenda and reveal 1 agenda from the top of the deck"
    (`assets/data/action_cards/action_cards.json:1036`, `docs/rules_tirules/C_action_cards.md:581-584`);
    Quash / Political Favor the same (`docs/rules_tirules/F_xxcha.md:14-26`).
  - User decision 2026-12-19 (Polish session): literal reading - discard first, then reshuffle; the vetoed card
    may come back when it is the only one. No ruling covers it explicitly; the decision is final.
- Rules docs to fix first: `docs/rules/R53.md:196` "⚠ Unplayable when the agenda deck is empty" (no source,
  contradicts R51) -> replace with the reshuffle rule + the user decision; `docs/rules/R51.md:30` cites
  `R_agenda_phase` for the reshuffle rule - the source is `R_component_limitations.md:20`.
- Code: `src/core/agenda_phase.py:1994-1996` (`veto_agenda` raises "The agenda deck is empty." before the
  discard at `:1997-2008`); the same guard in `src/core/hooks/reactions_agenda.py:893-897` (Veto
  playability) and `src/core/hooks/factions/xxcha.py:247-248, 283-284` (Quash, Political Favor).
  `src/core/card_draw.py:518-525` `draw_agenda` already reshuffles; `_open_top_agenda`
  (`agenda_phase.py:~1490`) draws through it.
- Tests to extend: `tests/rulings_general/test_rulings_ac_agenda_riders.py:455-514` (Veto),
  `tests/factions/test_rulings_xxcha.py:148-230`, `tests/test_reactions_agenda.py:303-306` (currently
  "empty deck and empty discard" - re-read it: after the change Veto is playable there too, because the vetoed
  card itself goes to the discard first).
- Guard: `tests/test_ruling_coverage.py` (`@ruling` marker on the new tests).

## Steps

1. `docs/rules/R53.md:196`, `docs/rules/R51.md:30` - rules text and citation as in Context.
2. `src/core/agenda_phase.py` - remove the empty-deck guard in `veto_agenda`; the discard-then-draw order does
   the rest.
3. `src/core/hooks/reactions_agenda.py`, `src/core/hooks/factions/xxcha.py` - remove the same guards (one
   shared condition if any guard is still needed; do not keep three copies).
4. Tests: Veto with an empty deck and a non-empty discard reveals a card from the reshuffled discard; Veto with
   an empty deck and an empty discard reveals the vetoed agenda again; Quash and Political Favor offered with an
   empty deck.

## Done when

- The new tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Veto / Xxcha / agenda tests stay green (the old "unplayable on empty deck" expectation is updated, named in
  `## Result`).

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_ac_agenda_riders.py tests/factions/test_rulings_xxcha.py tests/factions/test_xxcha.py tests/test_reactions_agenda.py
uv run pytest -q -n auto -k "veto or quash or political_favor or agenda" tests --ignore=tests/engine
uv run pytest -q tests/test_ruling_coverage.py
uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_agenda.py src/core/hooks/factions/xxcha.py
uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_agenda.py src/core/hooks/factions/xxcha.py
```

## Out of scope

- `card_draw.py` (already correct), riders (T-0780), Predictive Intelligence (T-0782), frontend.

## Result

### Changed files

- `docs/rules/R53.md` — replaced the unsourced "⚠ Unplayable when the agenda deck is empty" with the
  discard-first reshuffle rule (`R_component_limitations.md:20`, purged `:29`) and the user decision
  (2026-12-19: literal order, the vetoed agenda can come back when it is the only card).
- `docs/rules/R51.md` — corrected the reshuffle citation from `R_agenda_phase.md` to
  `R_component_limitations.md:20` (purged cards excluded `:29`).
- `src/core/agenda_phase.py` — removed the empty-deck guard in `veto_agenda` (docstring Raises updated).
- `src/core/hooks/reactions_agenda.py` — removed `_veto_ok` and the condition on `declare_reaction`.
- `src/core/hooks/factions/xxcha.py` — removed the empty-deck guards in Quash (`_quash_window`) and
  Political Favor (`_favor_condition`).
- `tests/rulings_general/test_rulings_ac_agenda_riders.py` — new tests:
  `test_veto_with_an_empty_deck_reveals_from_the_reshuffled_discard`,
  `test_veto_with_an_empty_deck_and_discard_reveals_the_vetoed_agenda_again` (tagged
  `C_action_cards/veto/1`, `R_component_limitations/rules-reference/5`).
- `tests/factions/test_rulings_xxcha.py` — new tests:
  `test_quash_with_an_empty_deck_is_still_offered`,
  `test_political_favor_with_an_empty_deck_is_still_offered` (tagged with the Xxcha ruling IDs and
  `R_component_limitations/rules-reference/5`).
- `tests/test_reactions_agenda.py` — updated the old "unplayable on empty deck" expectation:
  `test_veto_bez_karty_w_talii_jest_niezagrywalne` renamed to
  `test_veto_pusta_talia_ujawnia_odrzucona_agende_ponownie` (Veto is playable, the vetoed agenda returns).

### QA

- `uv run pytest -q tests/rulings_general/test_rulings_ac_agenda_riders.py tests/factions/test_rulings_xxcha.py tests/factions/test_xxcha.py tests/test_reactions_agenda.py tests/test_ruling_coverage.py` — 204 passed (also covers `tests/test_ruling_coverage.py`).
- `uv run pytest -q -n auto -k "veto or quash or political_favor or agenda" tests --ignore=tests/engine` — 1279 passed, 1 skipped.
- `uv run python -m tests.rulings xxcha` — preview ran cleanly.
- `uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_legal_pax_political_secret.py tests/engine/test_legal_no_additional_votes.py tests/engine/test_legal_choices.py tests/engine/test_legal_cache.py tests/engine/test_legal_agenda_riders.py` — 121 passed (617.92s).
- `uv run ruff check <changed src + tests>` — All checks passed.
- `uv run mypy <changed src + tests>` — Success, no issues found in 6 source files.

### Anti-vacuity

Temporarily re-added the guards in `agenda_phase.veto_agenda`, `reactions_agenda` (`_veto_ok` + condition) and
`xxcha.py` (Quash, Political Favor), ran the five new/updated tests, then removed them again:

- `test_veto_with_an_empty_deck_reveals_from_the_reshuffled_discard` — failed with
  `ValueError: There is no open window for this card right now.` (action_cards.py:235, via `_play`).
- `test_veto_with_an_empty_deck_and_discard_reveals_the_vetoed_agenda_again` — failed at
  `tests/rulings_general/test_rulings_ac_agenda_riders.py:538: AssertionError: assert False` (`_playable(state, registry, "p1", "veto")`).
- `test_quash_with_an_empty_deck_is_still_offered` — failed at
  `tests/factions/test_rulings_xxcha.py:252: AssertionError: assert 'The agenda deck is empty.' is None`.
- `test_political_favor_with_an_empty_deck_is_still_offered` — failed at
  `tests/factions/test_rulings_xxcha.py:271: AssertionError: assert False` (`_playable(... "favor")`).
- `test_veto_pusta_talia_ujawnia_odrzucona_agende_ponownie` — failed at
  `tests/test_reactions_agenda.py:308: AssertionError: assert False` (`_playable(state, registry, "p1", "veto")`).

After restoring the removal: 5/5 green (and the full 204-test targeted run green, see QA).

### Skipped checks

- Full backend suite (`uv run pytest -q -n auto --dist worksteal`) — not required by the ticket QA; targeted suites above cover the change.

### Attempt 2

Confirmed the reported infinite loop in `agenda_phase._open_top_agenda` (:1504-1528): `card_draw.draw_agenda`
reshuffles the discard pile into the deck when the deck is empty (`card_draw.py:520-524`), so a card that
`discarded_on_reveal` sends back to the discard pile can be drawn again forever. It is now reachable via Veto
with the only law in play being a discard-on-reveal card (Judicial Abolishment / Miscount Disclosed / New
Constitution) and an empty deck+discard pile: `remove_law` discards the law, the reshuffle redraws it, it is
discarded on reveal, and the loop never terminates.

Rules search for "every remaining agenda is discarded on reveal / no agenda can be revealed": **no source
covers it**. Checked `docs/rules_tirules/R_agenda_phase.md` (reveal/vote/resolve only), `R_agenda_card.md`,
`R_component_limitations.md:20,29` (deck depletion reshuffles discard; purged cards excluded),
`C_agendas.md` (Covert Legislation :89, Classified Document Leaks :47, Judicial Abolishment :171-173,
Miscount Disclosed :219-235, New Constitution :241-243 — all assume another agenda exists), `F_xxcha.md:85`,
`docs/rules_pax/C_agendas.md`, and `docs/rules/R51.md` (51.6 and decisions). None defines the outcome when
the discard-on-reveal condition matches every card in the pool.

No code was changed in Attempt 2. Waiting for the ruling-as-question below; once decided, the loop will
terminate when a card already discarded-on-reveal in the same call is drawn again, and the decided outcome
will be implemented with a test and cited in `docs/rules/R51.md`.

### Attempt 3

User decision 2026-12-20 on the `## Question`: option B — open the card anyway after one full pass (no rules
source).

Changed files:
- `src/core/agenda_phase.py` — `_open_top_agenda` keeps a `seen_discarded` set of target cards
  (`hidden or card`) that triggered `discarded_on_reveal` in this call; if the same target is drawn again,
  the loop falls through to the existing `_open_card` path and opens it normally (no new phase-flow logic).
- `docs/rules/R51.md` — added Decisions entry 6: user decision 2026-12-20 (no tirules source), open the
  card anyway after one full pass, discard-first reshuffle still applies, with the test reference.
- `tests/test_reactions_agenda.py` — added
  `test_sole_discard_on_reveal_card_is_opened_after_one_pass` (deck `["abolishment"]`, no laws, empty
  discard; `reveal_agenda` terminates and opens `abolishment`; `@pytest.mark.timeout(5)`).

QA:
- `uv run pytest -q tests/rulings_general/test_rulings_ac_agenda_riders.py tests/factions/test_rulings_xxcha.py tests/factions/test_xxcha.py tests/test_reactions_agenda.py tests/test_ruling_coverage.py` — 205 passed.
- `uv run pytest -q -n auto -k "veto or quash or political_favor or agenda" tests --ignore=tests/engine` — 1280 passed, 1 skipped.
- `uv run python -m tests.rulings xxcha` — preview ran cleanly.
- `uv run ruff check <changed src + tests>` — clean after wrapping a comment line.
- `uv run mypy <changed src + tests>` — Success, no issues found in 6 source files.
- `uv run pytest -q tests/test_tickets.py` — passed (the `## Question` heading is marked `answered` so the
  ticket guard accepts `status: review` while keeping the question and `Answer:` line).

Anti-vacuity:
- Reverted the `seen_discarded` guard in `_open_top_agenda` (only via edit on `src/core/agenda_phase.py`), ran
  `tests/test_reactions_agenda.py::test_sole_discard_on_reveal_card_is_opened_after_one_pass`; the test hit
  the pytest `@pytest.mark.timeout(5)` `Timeout` inside `agenda_phase.reveal_agenda` (line 324) ->
  `_open_top_agenda` draw/discard loop, exit 1.
- Restored the guard: the same test passed (`1 passed in 0.72s`), and the targeted 205-test run is green.

Skipped checks: engine `test_legal*.py` was not rerun for Attempt 3 (the only change is terminating the
reveal draw/discard loop; the legal-move surface is unchanged and was green in Attempt 1).

## Question (answered)

**Answer:** Option B — user decision 2026-12-20: open the card anyway after one full pass (no rules source).

When an agenda is being revealed (`_open_top_agenda`, including a Veto/Quash/Political Favor replacement)
and **every** remaining agenda card is discarded on reveal (e.g. all cards are Judicial Abolishment /
Miscount Disclosed / New Constitution while no laws are in play, and the discard pile is also empty except
for cards just discarded), the draw/discard loop must terminate after seeing a card it already discarded on
reveal in this call. What should happen at that point?

- **A — reveal nothing / skip this agenda slot**: discard the cycle cards (they stay in the discard pile),
  reveal no agenda, and continue (for the agenda phase, advance to the next agenda/ready planets; for a
  Keleres Executive Order session, end the session). If chosen, specify whether an agenda-phase slot is
  simply skipped or the whole agenda phase ends.
- **B — open the card anyway**: after one full pass, ignore the discard-on-reveal replacement and open the
  next card normally (players vote on it as-is) so a card is always revealed.
- **C — other**: specify exact behaviour.
