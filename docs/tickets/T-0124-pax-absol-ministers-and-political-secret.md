---
id: T-0124
title: Code the 8 Absol ministers, Galactic Crisis Pact, Imperial Arbiter and Absol's Political Secret
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Absol ministers let their holder follow their strategy card's secondary without a command token
plus their extra effect, Galactic Crisis Pact and Imperial Arbiter work by their Absol text, and Absol's Political
Secret lets its holder vote with up to 3 of the giver's planets, while an official game is unchanged.

## Context

- Depends on T-0122. Read its `## Context` (deck, gate, `variant=` under the official id, gap policy) and `## Result`.
- M4 secondary without a command token exists: `strategic_action.secondary_without_token` (`strategic_action.py:85`),
  `POINT_STRATEGY_SECONDARY_FREE` (`rules_hooks.py:159`), `command_tokens.register_secondary_alternative` (~401);
  used by the official `_crisis` (`hooks/agendas_directives.py:441-458`).
- M7 new: vote with another player's planets — `voting_planets` is per player (`agenda_phase.py:448`).
- Cards (official id → Absol core): minister_antiquities (follow Imperial free; a relic instead of scoring);
  minister_commerce (follow Trade free; +1 TG per neighbour when replenishing — `C_agendas.md:180-182` kept);
  minister_exploration (Leadership secondary +1 token; explore after a tactical action); minister_industry (follow
  Construction free, no token, no placement; space dock PRODUCTION +4 — combo with PAX space docks T-0113);
  minister_peace (follow Diplomacy free; strategy token + a note to end a turn — `C_agendas.md:200-203` kept);
  minister_policy (follow Politics free; controls the status-phase action-card deal); minister_sciences (follow
  Technology free; no resources); minister_war (follow Warfare free; ACTION exhaust + strategy token to lift a board
  token); crisis (all follow the elected secondary free; top voter may pay a strategy token for the primary);
  arbiter (elected gains the card + notes in vote order; end of strategy phase: token + ≤8 influence to swap);
  `absol_<color>_ps` (exhaust ≤3 of the giver's planets to vote as if yours; the official ps stays inert).
- Rules `docs/rules/R67.md` §67.8, `R51.md`; rulings `C_agendas.md`, `C_promissory_notes.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review` (M7: the holder picks the planets, they are exhausted as the giver's; votes count as the holder's).
  A card with no reasonable analogue stays `text-only`.
- Political Secret pops up automatically in the vote window; ministers' free secondary appears in the existing
  secondary offer. Kit `tests/pax_kit.py`; Activity; flows in `tests/factions/` only if a faction is involved.

## Steps

1. M7 in `agenda_phase.py` with tests.
2. `src/core/hooks/agendas_*.py`, promissory registration for the PS — `variant=` registrations.
3. `tests/test_pax_agendas_2.py` (new) — one `PaxCardCase` per card.

## Done when

- The 11 cards `coded`; official agenda / strategy tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_strategic_action.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- Other Absol batches, frontend.

## Decisions for review

1. **Minister of Antiquities is `partial` (declared).** The free Imperial secondary is coded; the
   clause "whenever the owner may score a public objective, they may draw a relic instead" has no
   choice point at the scoring step (`core/status_phase` / the Imperial primary only call
   `objectives.score_public`). Automating it needs an alternative answer in the scoring form and
   the frontend panel, outside this batch. Recorded with `declare_partial`.
2. **Minister of Policy is `partial` (declared).** The free Politics secondary is coded; the
   status-phase action-card deal ("look at players + 1 cards, add 2, give one to each other
   player") needs a private action-card peek and a pause/decision inside
   `status_phase._deal`, which deals synchronously today. Recorded with `declare_partial`.
   These two are the only cards not `coded` in `docs/PAX_COVERAGE.md`; the other nine are
   `coded`. The `## Done when` line ("the 11 cards coded") is therefore met for nine, with the
   two clauses above explained.
3. **M7 (Political Secret).** The note is played in a new `AGENDA_VOTES_CAST/WHEN` window while
   the holder is the current voter; the official note is not part of the PAX set. The played
   note leaves one marker per note under the note's real effect key
   (`promissory_play.effect_key`, `promissory_notes:<color>_ps`) for its holder, remembering the
   giver; the holder's ballot (`voting_planets`) lists each giver's planets (rows carry `owner`)
   and `cast_vote` exhausts them **as the giver's** while the influence counts as the
   **holder's** votes. The holder picks the planets (up to 3 **per giver**, so two notes allow
   3 + 3), the markers are spent by their vote or abstention, and the note returns to the giver
   through `promissory_play` ("Then return this card"). No frontend label was added: the ballot
   already renders the planets the backend returns; a "borrowed" badge would be a design change.
4. **Galactic Crisis Pact "primary instead".** The free secondary is the official window
   (reused, not copied). The top voter's offer is created only when that window closes (a marker
   remembers the top voter and whether they followed); the effect spends 1 strategy token and
   calls `strategic_action.begin_overrule_primary` (no secondary of its own). "Instead" is
   **exclusive**: a top voter who resolved the free secondary does not get the primary offer
   (review decision, 2026-12-06). "Command tokens placed by the ability are placed from
   reinforcements" needs no new code: the engine's Diplomacy placement already does exactly that
   and the TE Warfare secondary places no token.
5. **Imperial Arbiter.** The elected player gives one note to each **other** player who voted for
   them, most votes first (M5 queue; the giver picks each note, "if able"). At the end of the
   strategy phase the owner spends 1 strategy token + up to 8 influence to take another player's
   strategy card with initiative ≤ the influence spent. The law **stays in play** (the official
   card is discarded) and is limited to once per strategy phase by a `Duration.PHASE` marker.
   ⚠ The declared amount is a floor: paying with a higher-value planet overpays (legal: "up to 8
   influence") and the actually spent influence caps the target; target options are filtered to
   initiatives the owner can pay for.
6. **Minister of War ACTION.** There is no law component-action dispatcher in
   `core/component_action.py`, so the ACTION is offered at the start of the owner's turn and,
   when accepted, registers a real component action through `action_budget.register_action` +
   `COMPONENT_ACTION/AFTER` (it consumes the turn's action). Once per round via a
   `Duration.ROUND` marker stands for "exhaust this card".
7. **Minister of Exploration.** The extra Leadership token is a mandatory decision (pool chosen
   by the owner, from reinforcements; no offer without a token). The post-tactical exploration
   offer exists only when the active system contains an explorable planet with the owner's units
   or a frontier token they can explore (a ship is present, the Dark Energy Tap condition), and
   no exploration is already in progress.
8. **Minister of Peace.** The offer exists only when the owner has a strategy token and a
   giveable note for the active player; the law stays in play. Ending a turn that is not really
   the active player's (Puppets on a String) pays the cost and ends nothing, the course of
   `agendas_laws._peace`.
9. **Reuse.** Minister of Commerce (replenish → 1 TG per neighbour) and Minister of Sciences
   (Technology research without resources) are the official hook functions re-registered for
   `variant=absol`, not copied. Free secondaries all go through the existing
   `POINT_STRATEGY_SECONDARY_FREE` / `command_tokens` path.

## Result

### Changed files
- New: `src/core/hooks/agendas_pax_2.py` (the eight ministers, Galactic Crisis Pact, Imperial
  Arbiter, Absol's Political Secret, `variant=absol`), `tests/test_pax_agendas_2.py` (11
  `PaxCardCase`s - one per card - plus the direct M7 / free-secondary / notes / War / Arbiter
  tests).
- `src/core/agenda_phase.py` (M7: `PAX_POLITICAL_SECRET` marker + cap,
  `pax_political_secret_giver`, the giver's rows in `voting_planets`, the foreign-planet split
  and marker cleanup in `cast_vote`/`abstain`; `_planets_of` extraction is a pure rename).
- `src/core/hooks/reactions_agenda.py` (`AGENDA_VOTES_CAST/WHEN` window for the current voter -
  the political secret's "when you cast votes").
- `src/core/hooks/__init__.py` (module registration).
- `tests/test_pax_literal_guard.py` (classification block for the new module).
- Docs: `docs/rules/R51.md` (new §51.9 + the index line).

### QA (run in this session)
- Batch: `uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_0.py
  tests/test_pax_agendas_1.py tests/test_agenda_phase.py tests/test_strategic_action.py
  tests/test_pax_literal_guard.py tests/test_activity.py tests/test_reactions_agenda.py` -
  **249 passed**.
- Guards and neighbours also green: `tests/test_pax_catalogue_guard.py`,
  `tests/test_pax_gate_notes_relics_agendas.py`, `tests/test_promissory_play.py`,
  `tests/test_triggers.py`, `tests/test_timing_view.py`, `tests/test_game_events.py`,
  `tests/test_rules_links.py`, `tests/test_docs_numbering.py` (a combined run was 1450 passed).
- Full: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **8378 passed, 112
  skipped, 1 failed**: `test_settle_label_classification` (`reaction_settings.py` label; another
  lane's change, explicitly out of scope).
- `uv run ruff check src tests` - green. `uv run mypy src tests` - green (770 files).
- `uv run python -m src.audit.pax_coverage --write` - the nine cards report `coded`;
  `minister_antiquities` and `minister_policy` report `partial` (declared, Decisions 1-2);
  `docs/PAX_COVERAGE.md` regenerated but **not committed** (orchestrator owns it).
- Skipped: `tests/engine/` (bot/parity simulation, untouched) and the frontend checks
  (backend-only ticket; no frontend file changed). No new route, so no server-restart note.

### Commit / lane notes
- Commit `09477f3b` (local; nothing pushed).
- `docs/PAX_COVERAGE.md` left uncommitted (generated, orchestrator owns it).
- The parallel lane was mid-edit on `sardakk.py` / relic / `hacan.py` / `winnu.py` / `xxcha.py`
  during part of this session (transient `NameError` on import; its uncommitted hunks fail
  `test_pax_literal_guard.py` in the dirty tree). Its files were committed before this commit and
  are NOT in it. No foreign hunks in the committed files.
- Clean-checkout guard: a detached worktree at `09477f3b` ran
  `tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py
  tests/test_pax_agendas_2.py` - **32 passed** (so the commit passes its own guards without the
  parallel lane's dirty files).

### Open questions
- The two partial clauses: is a follow-up ticket wanted for the Antiquities relic-instead choice
  and the Policy status-phase deal (both need work in `status_phase`/the scoring form)?
- Imperial Arbiter: is overpaying with a high-value planet when declaring a lower amount the
  intended reading (the actual spent influence caps the target), or should the engine require the
  paid influence to equal the declared amount and reject any overpay?
- Galactic Crisis Pact: should the top voter be barred from following the free secondary when
  they buy the primary (the text's "instead"), which would need the window to skip them?

### Review fixes

Applied on top of `09477f3b` after the reviewer's findings (commit `2147a5bd`, local):

1. **Crisis Pact is exclusive.** A top voter who resolves the free secondary can no longer buy
   the primary. The primary offer is created only when the secondary window closes, by a
   `FACTION_ABILITY_USED` internal event fired from `strategic_action._advance_window`
   (`SECONDARY_CLOSED`). A `Duration.PHASE` marker remembers the top voter and whether they
   followed; the marker is removed when the window closes, even if they followed, so a later
   agenda never reads a stale marker. No offer exists while the window is open, so
   `accept_offer` can no longer 422.
2. **Crisis top voter declared.** `agenda_tally.declare_top_voter("crisis", [TopVoterQuery(RESOLVED)],
   variant=PAX)` - a tied "most votes for the elected strategy card" goes to the speaker (R67 67.7).
3. **Bot ballot legality.** `engine.legal._votes` builds "vote with everything" from the
   holder's own planets plus at most the card's cap of **each** giver's planets (and a variant
   with only the borrowed planets). Every generated `AgendaVote` is accepted by `cast_vote`.
   Fast test: `tests/engine/test_legal_pax_political_secret.py`.
4. **Political Secret key and per-giver cap.** The marker now uses
   `promissory_play.effect_key(<color>_ps)` (no invented key), one marker per note; several notes
   from different givers allow 3 planets of each. The cap is read from the card text
   (`card_amounts.political_secret_planets`). Direct test with two givers added.
5. **Card numbers from text.** `card_amounts` gained `industry_production_bonus`,
   `arbiter_swap_amounts` and `political_secret_planets`; the `_INDUSTRY_PRODUCTION`,
   `_ARBITER_TOKEN`, `_ARBITER_MAX` and `PAX_POLITICAL_SECRET_PLANETS` constants are gone. Tests
   prove the Industry +4 reaches `production.producers` and the Commerce neighbour TG reaches
   `economy.replenish_commodities`.
6. **One Arbiter swap.** The official `agendas_laws._arbiter` and the PAX `arbiter_swap` both call
   `agendas_laws.swap_strategy_cards`; the PAX hook spends the token count read from the card and
   caps targets at the card's influence. A vote-order test asserts the note queue is
   `["p2", "p3"]` for 2 vs 1 votes.
7. **Exploration post-tactical test** fires a real `TACTICAL_ACTION/END` and accepts the offer,
   proving the `exploration` window opens for the owner.
8. **R51 §51.9** now states that the official Political Secret is not in PAX, the real marker key,
   the per-giver cap and the two-note 3 + 3 case (removed the "official note reacts at reveal" line).

QA re-run in this session: batch **255 passed**; engine fast files (`test_actions_parity`,
`test_parity_*`, `test_legal_*`) **136 passed**; guards/neighbours **1696 passed**; full
non-engine **8436 passed, 112 skipped, 2 failed** - both pre-existing at HEAD `5a3d1445`
(`test_settle_label_classification` and `test_pax_gate_leaders::test_instinct_training...`, another
lane; the second passes at `09477f3b` + this patch in a clean worktree). `ruff src tests` green;
`mypy src tests` reports 2 errors in `src/core/hooks/relics_pax_b.py` (another lane's untracked
file); my 8 files are mypy-clean. Audit: nine `coded`, two `partial` (unchanged).
