---
id: T-0274
title: Every public action reaches the Activity feed with its key detail; explored cards pop up for everyone
status: done
owner: builder
scope: mixed
created: 2026-12-09
---

## Goal

Other players see what a player did: which system they activated and with what, what they explored and which
card came out and what it gave, which technology they researched, which component action they used, what they
produced. The explored card is revealed to every player in the existing card-reveal banner, as the rules say.
Hidden information (hand contents, drawn action cards, unscored secrets, which promissory note was traded) never
appears. User report 2026-12-09: "I barely see what someone does".

## Context

- Rulings (checked by `rulings` 2026-12-09): `R_exploration.md:31` (notes/2: every exploration card is revealed
  to all before resolution, fragments and attachments included), `:24` (fragments faceup), `:23` (attachments),
  `:19` + `R_frontier_tokens.md:18` (frontier draws, same reveal); `R_relics.md:12`; hidden:
  `R_action_cards.md:12,15` (drawn card hidden, count public), `R_objective_cards.md:42` (unscored secret hidden),
  `R_promissory_notes.md:18,26-27` (trade public, the specific note may stay hidden). `R_exploration/notes/2`
  has no test and no status entry - this ticket adds the test.
  Activation/production/research being public follows from the board and faceup tech (`R_technology.md:10,17`);
  the wording is ours.
- Today (explore 2026-12-09):
  - exploration draw `src/core/activity.py:536-538` carries only the planet; card arrives as fact
    `explore_card` (`activity.py:1894-1902`) -> `describeActivity.tsx:922`; resolve `detail` (what happened,
    built at `activity.py:1992-1997`) is never rendered (`describeActivity.tsx:617-622`).
  - tech purchase label `technology:ability:<id>` (`src/api/routers/technology.py:98`) is not parsed -> generic
    "researched a technology" (`describeActivity.tsx:203`).
  - component action `describeActivity.tsx:365-375` prints "used a component" when `subject == "other"`.
  - activation `describeActivity.tsx:327` names only the system; production `:350` no units in the headline.
  - Card reveal banner: `frontend/src/.../NotificationArea.tsx:23`, `CardRevealBanner.tsx:111-137`, fed by
    `card_revealed` facts; exploration draws are not `card_revealed`, so watchers see nothing. The exploration
    window is actor-only by design (`ExplorationOverlay.tsx:334,345`) - keep that.
- `docs/rules/R46.md:36` lists frontier exploration as TODO but it exists (`exploration_frontier.py:30-60`) - fix.
- User decision 2026-12-09 (Distant Suns, review follow-up): during the choice both drawn cards are visible ONLY
  to the exploring player - `project_strict` redacts `ExploreCurrent.candidates` (and the pending `card_id`) for
  everyone else. After the choice the chosen card is public and the unchosen one goes to the exploration discard
  pile, which stays public (do NOT redact `exploration_discard`). Recorded in `docs/rules/R46.md`.
- Starts after T-0268 (it also edits `activity.py` / `describeActivity.tsx`).

## Steps

1. `src/core/activity.py` - exploration draw: the card is the subject (planet/space/frontier in the detail);
   emit a `card_revealed` fact for the drawn exploration card so every client's banner shows it. Research:
   parse `technology:ability:<id>` into a `tech.research` event with the tech name. Component action: resolve
   the real component name instead of `other`. Activation: include ships moved in (count per type, from the
   existing `moved` facts). Production: units produced in the headline.
2. `describeActivity.tsx` - render the resolve `detail`, the tech name, the component name, the fleet and the
   produced units. Plain English, short.
3. Visibility: nothing above may leak a hidden item - check against `core/visibility.project_strict` and the
   private-event guard (`docs/rules/R44.md:82-92`).
4. `docs/rules/R46.md:36` - drop the stale frontier TODO.
5. Tests: `tests/test_activity.py` - `@ruling("R_exploration/notes/2")` the draw event names the card and a
   `card_revealed` fact is present for a watcher's projection; research names the tech; component action
   names the component; a drawn action card does not appear. Vitest: new `describeActivity.publicActions.test.tsx`
   for activation, move, explore draw + resolve detail, research, production, score.

## Done when

- A watcher's feed reads e.g. "Red activated Mecatol Rex with 2 cruisers, 1 carrier", "Red explored Lodor:
  Mirage Hunt - gained 1 trade good", "Red researched Gravity Drive", and the exploration card pops up in the
  card-reveal banner for everyone.
- Hidden items never appear (test).
- `tests/test_activity.py`, `tests/test_ruling_coverage.py` green; new vitest green.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_exploration.py tests/test_ruling_coverage.py tests/test_visibility.py
uv run ruff check src/core/activity.py src/api/routers/technology.py tests/test_activity.py
uv run mypy src/core/activity.py tests/test_activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications
```

If a named test file or folder does not exist, use the one that covers the module and say so in `## Result`.
The new vitest file is `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.publicActions.test.tsx`.

## Out of scope

- Any new visual element (an always-visible "last action" strip is a later design ticket).
- Transactions between reveal and resolution (`R_exploration.md:32`, TODO in R46) - separate ticket.
- Trailer files of the parallel session.

## Result

### Distant Suns visibility (user decision 2026-12-09)

Answered: during the choice both drawn cards are visible ONLY to the exploring player. Implemented as
`project_strict` redacting `ExploreCurrent.candidates` (hidden stubs, count kept) and the pending
`card_id` for every viewer but the explorer; `GET /exploration` shows another seat no `current` while
the pair is pending (the raw state never reaches a client without an envelope projection either). After
the choice the chosen card is public as usual and the unchosen one goes to `decks.exploration_discard`,
which stays public (deliberately NOT redacted). Recorded in `docs/rules/R46.md` (dated line) and in
`## Context`; tests: `tests/test_visibility.py::test_distant_suns_pair_is_only_the_explorers_view`
(own view keeps both; watcher gets `hidden`; after the choice the chosen card and the discard are
public) and `tests/test_network_game.py::test_exploration_pair_stays_with_the_explorer` (`/exploration`).

### Changed files

- `src/core/activity.py`
  - `explore.draw`: the drawn card is the subject, the planet (or `frontier`) the detail, actor =
    the exploring player. `public_card_facts` now also emits `card_revealed` (detail `drawn`) for a
    newly revealed exploration card, which is what the existing card-reveal banner reads. Distant
    Suns' uncommitted pair (`candidates`) is NOT announced - only the card the player chose.
  - New `_unlabelled_entry` + `_research_tech`: a quiet label that gains exactly one technology
    becomes `tech.research` with the technology as its subject ("researched Gravity Drive") instead
    of the generic `misc/update`.
  - `technology:ability:<id>` parses to `tech.ability` with the technology as subject.
  - `tactical.component` (`component-action:other`) now takes the real component from its own
    public facts (`action_card` / `tech_exhausted` / exhausted `relic`) and stores its kind in
    `detail`; no hidden hand id can reach it.
  - `explore.resolve` keeps only the engine's summary in `detail` (never the raw option id).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`: rendered the
  resolve summary, the research/technology-ability name, the component name, the fleet per type
  (activation + move), the produced units, and the exploration card in `explore.draw`. Suppresses
  the duplicate `tech` / `action_card` fact line when the headline already names it (same pattern
  as `tactical.capture`). Old entries (subject = planet, no detail) still render.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.publicActions.test.tsx`
  (new): activation, move, explore draw, explore resolve, research, production, score, component.
- `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.test.tsx`: one case
  for an exploration draw (`card_revealed` with detail `drawn`) reaching the existing banner.
- `tests/test_activity.py`: research, technology ability, component action, drawn action card, and
  two `@ruling("R_exploration/notes/2")` tests (draw names the card + `card_revealed` survives a
  watcher's `project_strict`; Distant Suns' unchosen cards stay unnamed).
- `docs/rules/R46.md:36`: dropped the stale frontier TODO (frontier exploration, Ion Storm,
  Enigmatic Device exist).
- `tests/test_pax_literal_guard.py`: the new `"tactical"` literal in `_parse_tactical` (the
  `tech.ability` return tuple - a label parse, class `display`) counts 10, not 9.
- `frontend/.../ActivityPanel/describeActivity.offers.test.tsx` (T-0268, uncommitted): one typing
  fix only - `renderFacts` returned `Activity["facts"]` but returns `DescribedFact[]`, which made
  `tsc` red. Semantics untouched; the T-0268 tests still pass.
- `src/core/visibility.py`: `project_strict` hides a pending Distant Suns pair and its `card_id` from
  every viewer but the explorer (user decision 2026-12-09); `exploration_discard` untouched.
- `src/api/routers/exploration.py`: `GET /exploration` shows no `current` to a seat that is not the
  explorer while the pair is pending (the host/operator and the explorer keep the full window).
- `tests/test_visibility.py` + new case; `tests/test_network_game.py` + one route case.
- `src/api/routers/technology.py`: not changed (its `technology:ability:<id>` label was already
  correct; it is now parsed).

### Deviation from the ticket's diagnosis

`technology:ability:<id>` is NOT a research - it is a technology ability used outside an action
(`technology_abilities.use_free_ability`, e.g. Psychoarchaeology). Parsing it as `tech.research`
would have printed "researched Psychoarchaeology". Instead: that label names the technology
(`tech.ability`), and real research committed by a quiet label (`strategy:primary-step` and the
like) is named by `tech.research` from the state diff. The Done-when line "Red researched Gravity
Drive" is covered by the latter (the Technology card's secondary keeps its own named entry, with
the same tech fact underneath).

### QA

All commands from `## QA`, run in this session:

- `uv run pytest -q tests/test_activity.py tests/test_exploration.py tests/test_ruling_coverage.py tests/test_visibility.py` - 170 passed.
- `uv run ruff check src/core/activity.py src/api/routers/technology.py tests/test_activity.py` - All checks passed.
- `uv run mypy src/core/activity.py tests/test_activity.py` - Success, no issues.
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications` - exit 0.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications` - 27 files, 85 tests passed (9 of them the new file).

Extra regression runs: `tests/test_component_action.py`, `tests/test_pax_tech_generic_b.py`,
`tests/rulings_general/test_rulings_exploration.py` - green.

Literal guard: `tests/test_pax_literal_guard.py` - the new `"tactical"` literal in
`_parse_tactical` (the `tech.ability` return tuple, a label parse, not a component read) is
classified `display`; `_ALLOWED["src/core/activity.py"]["_parse_tactical"]["tactical"]` goes 9 -> 10.
`uv run pytest -q tests/test_pax_literal_guard.py` - 12 passed (the `agendas_pax.py::_seed_apply`
item is T-0271's, not touched here).

Skipped: no full-suite run and no `tests/engine/` (untouched, slow); `npx vitest` covers only the
two folders named in `## QA`, not the whole frontend suite. `tests/test_tickets.py` (ticket format
guard) run after this edit: 6 passed.

### Anti-vacuity

Backend (production change disabled in `src/core/activity.py`, new tests run):

- `test_exploration_draw_names_the_card_and_reveals_it_to_watchers` -
  `assert (entry.action, entry.subject, entry.detail, entry.actor_id) == ("explore.draw",
  "abandonedkeel1", "lodor", "p1")` fails with `('explore.draw', 'lodor', None, 'p1')`
  (`tests/test_activity.py:661`).
- `test_distant_suns_choice_is_not_revealed_before_it_is_made` -
  `assert (entry.subject, entry.detail) == (None, "lodor")` fails with `('lodor', None)`
  (`tests/test_activity.py:695`).
- `test_research_names_the_technology` - `assert (entry.kind, entry.action, ...) == ("misc",
  "tech.research", "p1", "gd")` fails (action `update`).
- `test_component_action_names_the_played_action_card` - `assert (entry.action, entry.subject,
  entry.detail) == ("tactical.component", "sabotage", "action_card")` fails (subject `other`).
- `test_technology_ability_names_the_technology` - `assert entry is not None` fails: the label
  produced no entry at all without the parse branch.
- Result with the change restored: `6 passed`.

Frontend (new file only, headline cases reverted to their previous text and `unitList` forced to
`null`): 7 of 9 fail (`activation ... ships moved in`, `move names the fleet`, `explore draw`,
`explore resolve`, `research`, `production`, `component action`); the 2 pre-existing behaviours
(`activated <system>`, `scored <objective>`) stay green. Restored: `9 passed`.

`CardRevealBanner.test.tsx` gained a contract case only: the banner code did not change, so that
test stays green either way - the new behaviour (emitting `card_revealed` for an exploration draw)
is the backend test above, which fails when the fact is removed.

### Open questions

- The Done-when example "activated Mecatol Rex with 2 cruisers, 1 carrier" cannot come from the
  activation commit: `/tactical/activate` and `/tactical/move` are separate snapshots. Activation
  renders the fleet only when the entry carries `moved` facts (no path does today); the move entry
  now reads "moved 2 cruisers, 1 carrier from A to B". If the orchestrator wants one line for
  "activate + move", that is a grouping/UI decision for the later "last action" ticket.
- `R_exploration/notes/2` already had a test (`tests/rulings_general/test_rulings_exploration.py::
  test_revealed_exploration_card_is_public`), contrary to the ticket's Context; the two new tests
  cover the feed/banner side.

### Attempt 2 — review fixes

Status `review`. All review items are fixed:

- 1 (part). A pending Distant Suns pair is no longer named by any fact: `explore_card` and
  `card_revealed` are emitted only once the player has committed to one card (the `choose` commit,
  R_exploration/notes/2), so no candidate leaks through the feed and the banner pops at the choice.
  Backend test extended for the draw (no card named) and the choice (card revealed).
- 2. `visibility.project_strict` now hides `ExploreCurrent.candidates` and the pending `card_id` from
  every viewer but the explorer; `GET /exploration` returns no `current` to another seat while the
  pair is pending; `exploration_discard` stays public (user decision 2026-12-09, see above).

- 3. `tech.research` / `tech.gained` entries now pass `**base` (`activity.py` `_unlabelled_entry`),
  so round and phase are the commit's; the research test asserts both.
- 4. `describeActivity.tsx` `explore.draw`: a `detail` without a `subject` (pending Distant Suns
  pair, or any future shape) reads "explored Lodor" - no empty planet name; the card is appended
  only when the backend names it. Vitest case added.
- 5. `tech.ability` takes its actor from the `tech_exhausted` fact for that technology when present
  (a non-active player may use an ability), else the active player. New backend test.
- 6. A normal draw no longer prints the card three times: `explore_card` and `card_revealed` lines
  are suppressed when the `explore.draw` headline already names that card (other entries still show
  them). The banner keeps reading the fact.
- 7. `_RESEARCH_LABELS = ("strategy:primary-step",)`: only a research route reads "researched"; any
  other quiet entry that adds one technology becomes `tech.gained` ("gained <tech>", actor = the
  player who gained it). New backend test for a relic route; new vitest case.
- 8. The `tech.ability` comment in `_parse_tactical` is English.
- 9. `componentName`'s last fallback is `a component` instead of a prettified raw id, matching its
  docstring. Vitest case for an unknown id.

QA after the fixes (this session):

- `uv run pytest -q tests/test_activity.py tests/test_exploration.py tests/test_ruling_coverage.py tests/test_visibility.py` - 173 passed (+ the new visibility case).
- `uv run pytest -q tests/test_pax_literal_guard.py` - 12 passed.
- `uv run pytest -q tests/test_network_game.py` - 38 passed (incl. the new `/exploration` case).
- `uv run ruff check src/core/activity.py src/core/visibility.py src/api/routers/technology.py src/api/routers/exploration.py tests/test_activity.py tests/test_visibility.py tests/test_network_game.py tests/test_pax_literal_guard.py` - All checks passed.
- `uv run mypy src/core/activity.py src/core/visibility.py src/api/routers/exploration.py tests/test_activity.py tests/test_visibility.py` - Success.
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications` - exit 0.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications` - 27 files, 88 tests passed.
- `uv run pytest -q tests/test_tickets.py` - 6 passed (status `review`, no `## Question`).

Anti-vacuity (Attempt 2, production change disabled then restored):

- item 3: `test_research_names_the_technology` fails on `assert (entry.round, entry.phase) == ...`
  without `**base` (entry round 1 / phase "").
- item 5: `test_technology_ability_belongs_to_the_player_who_exhausted_it` fails with actor `p1`
  instead of `p2`.
- item 7: `test_a_technology_from_another_route_is_gained_not_researched` fails with action
  `tech.research` instead of `tech.gained`.
- items 4/6/9: `explore.draw ... card once` (duplicate lines), `a Distant Suns draw with no card
  chosen` (empty planet) and `an unknown component id` (raw id) fail; the `tech.gained` headline
  case fails when its branch is removed. Restored: 12 passed.
- item 1 (feed part): `test_distant_suns_draw_names_no_card_until_the_player_chooses` fails
  (explore_card + card_revealed named `abandonedkeel1`) when the `not cur.candidates` guard is
  removed.
- item 2: `test_distant_suns_pair_is_only_the_explorers_view` fails (watcher sees the real ids) when
  the `project_strict` block is removed; `test_exploration_pair_stays_with_the_explorer` fails
  (`current` present) when the `/exploration` guard is removed.

No open items.
