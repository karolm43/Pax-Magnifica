---
id: T-0907
title: Activity names the component that was really used and explains every component on hover
status: done
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

Every card, agent, relic, ability or unit named in Activity shows what it does when you point at it. Yssaril using Ssruu as a copy of Captain Mendosa reads
"used Ssruu (as Captain Mendosa)", not "used Captain Mendosa".

## Context

- Spec: `docs/plans/notices-and-decisions.md` section 4. The notice of T-0908 uses the same sentences, so this goes first.
- Paths: `AP/` = `frontend/src/domains/game-shell/components/ActivityPanel/`. Line numbers of 2026-12-24.
- A name with a description is `<Named kind id>` (`AP/Named.tsx`, kinds at 22-38; without a hint it falls back to plain text, 320). `relic` and `ability` exist there and are never used.
- Names without a description in `AP/describeActivity.tsx`:
  - `componentName` (180-215): relic 187 and 208, ability 200, breakthrough 207.
  - `effect`, `ability_used`, `offer_lapsed`, `laws_blanked`, `commodities_as_tg`: 774, 778, 797, 801, 1579, 1599, 2245, 2256, 2448 (`resolveEffectName` in plain bold). This is where
    most leaders and breakthroughs go.
  - relic facts 737-740, 2084-2087; strategy cards 689, 756, 758, 1009-1019, 1506, 1642, 1653, 1724; agenda headline 1317 and outcomes 1324, 1334; predictions 511, 539, 786-788, 1481;
    units 1671, 2005, 2026, 2044, 2859, 2870, 2885.
  - Empty wording: 214 "a component", 894, 1078, 1392 "State updated".
- **Ssruu**: `src/core/hooks/factions/yssaril.py` `ssruu` (447) and `ssruu_relics` map a borrowed agent to `yssarilagent`; read it through `rules_hooks.leader_proxy`. The decision window
  names it in `src/core/offers.py` `_proxy_name`. The feed gets the borrowed id on two paths: ability notes (`src/core/activity.py` ~2130, for example `saar.py:486-488`) and the
  component label (`src/core/settle_labels.py:40`, `src/api/routers/faction_components.py:179`, parsed in `activity.py:703-707`).
- The user of the ability decides: on a requested deal (54.15) the owner uses their own agent, and Yssaril is only the one who asked. That line must not say Ssruu.
- Contract: `ActivityFact` in `src/core/activity.py`, generated `frontend/src/entities/data/activity.gen.ts`, guards `tests/test_activity_contract.py`,
  `tests/test_frontend_contracts_sync.py`. The backend sends ids, the frontend makes names.
- Face-down cards stay face down: a private id is never sent to get a hover.

## Steps

1. `src/core/activity.py`: one public field for the component that was really used when it borrows another one's text, filled centrally for both paths, not per faction.
2. `frontend/src/entities/data/activity.gen.ts`: regenerate.
3. `AP/describeActivity.tsx`: one function turns any component reference (also `leaders:<id>` and similar) into `Named`; the places above use it. A borrowed agent shows both
   descriptions. Planet outcomes and predicted planets get their planet description.
4. `AP/Named.tsx`: the missing hints; no second tooltip component.
5. Empty lines: every action the current code can produce names its component. The fallback stays for old saves only.
6. `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.named.test.tsx`: the guard. It walks every fact type and action of the generated vocabulary that carries
   a component and fails when the name has no description; exceptions are listed with a reason (face-down note, unknown id).
7. `tests/test_activity.py`, `tests/factions/test_yssaril.py`: Ssruu on both paths, a borrowed relic agent, and the requested deal.

## Done when

- Ssruu as Captain Mendosa reads so in the headline and in the fact line, with both descriptions; the same for a component action.
- A relic, a faction ability, an agent, a commander, a hero, a breakthrough, a strategy card and an agenda each show a description wherever the feed names them.
- The guard fails when a new fact names a component in plain bold.
- Export and search of the log still contain the plain names.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_activity_contract.py tests/test_frontend_contracts_sync.py tests/factions/test_yssaril.py tests/factions/test_flows_yssaril.py tests/test_visibility.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Which events are recorded; grouping and folding of the feed.
- The look of the lines and of the tooltip (T-0909).

## Result

One public field, `via`, on `ActivityFact` and `Activity`: the leader really used when the named component only lent its text (`yssarilagent`). `value` / `subject` keep the borrowed id, so old readers and
effects do not change. The feed reads "used Ssruu (as Captain Mendosa)" with both descriptions, in the headline, the fact line, a component action, a queued play and a copied relic agent (JR-XS455-O).

**How the user of the agent is found.** A note or an effect names the player it helps, not always the one who used the agent. The card that became exhausted in the commit decides (`_used_via`). On a requested deal the
owner's own agent is exhausted, so the line never says Ssruu.

### Changed files

- `src/core/activity.py`: `via`, `_borrowed_from`, `_used_via`, `_with_borrowed`; a copied relic agent reads as `component.use`.
- `AP/describeActivity.tsx`: `component()` is the one resolver of component references; `strategyCard()`, `unitName()`, outcomes with descriptions; an agent's use heads an unlabelled entry instead of its exhaustion.
- `AP/Named.tsx`: `via` (two descriptions in the same tooltip); generic promissory notes (`blue_sftt`) had neither a real name nor a description, now they have both.
- `AP/activitySearchText.ts`, `frontend/src/api/boardQueries.ts` (type): neighbours, for the new field.
- `frontend/src/entities/data/activity.gen.ts`: regenerated, content unchanged (no new fact type or action).
- Tests: `AP/describeActivity.named.test.tsx` (new guard), `tests/test_activity.py`, `tests/factions/test_yssaril.py`. Five older `AP` test files: only the matcher changed where a name is now its own element
  (`componentUse` also ignores letter case: the data has "Al'raith" and "Al'Raith" for one breakthrough).

### Risk cases

Written down after the code, not before it as `README.md` asks.

| Risk | Test |
|---|---|
| Requested deal (54.15) says Ssruu | `test_requested_deal_on_the_owners_agent_never_says_ssruu`; guard "a deal is headed by the owner" |
| Owner using their own agent / relic | `test_feed_owner_using_their_own_agent_is_not_ssruu`, `test_feed_names_a_copied_relic_agent` |
| Later commit of the same use, second use in a row | `test_feed_later_step_of_a_copy` |
| Own agent readied while Ssruu is exhausted (Artuno) | `test_feed_readied_artuno_is_the_nomads_own` |
| Play queued in a reaction pause | `test_feed_queued_copy_names_ssruu` |
| Face-down card gets an id | `test_face_down_note_id_never_reaches_a_rivals_feed` (`project_strict`) |
| Other players read other words | `test_feed_component_use_of_a_copy_names_ssruu` (`project_strict`) |
| Old save without `via` | `test_stored_entry_without_via_loads`; guard "an old entry without `via`" |
| Search loses the plain names | guard "the log search finds the entry by both plain names" |
| Bots | no test of their own: they play through the same HTTP routes and labels |

### QA

- `pytest` of the six files in `## QA`: 307 passed. `ruff check src tests`: clean. `mypy src tests`: no issues in 924 files.
- `tsc`: clean. `eslint` (`AP`, `boardQueries.ts`): clean. `vitest` `AP`: 401 passed; `game-shell` + `agenda` + `cards`: 1299 passed.
- Older tests of the feed, found by a search over `tests/` (77 files, without `tests/engine/`): 2695 passed, 1 failed:
  `test_tables.py::test_close_timeout_logs_table_and_never_closes_store_under_a_writer`. It waits on real threads with short timeouts and does not touch the feed; it passed in the two earlier parallel runs
  and the whole file passed 3 times alone (40 passed each). Probably load; the cause was not looked into.

### Anti-vacuity

- `_with_borrowed` and the headline `via` off: 5 failed, e.g. `test_borrowed_agent_note_names_the_leader_really_used`: `('effect', 'p2', None) != ('effect', 'p2', 'yssarilagent')`.
- Proxy read from the player of the note: `test_requested_deal_on_the_owners_agent_never_says_ssruu`: `('effect', 'p2', 'yssarilagent') != ('effect', 'p2', None)`.
- Exhausted-card check of a later step off: `test_feed_later_step_of_a_copy` and `test_feed_readied_artuno_is_the_nomads_own`: `'yssarilagent' != None`.
- `component()` back to plain bold: the guard had 50 failures, e.g. `ability_used: "Captain Mendosa" has no description`.
- `leaderUse` off: "the headline and the fact line say so" and "a deal is headed by the owner" failed.
- All restored, then the green runs above. The face-down, old-save and own-agent tests guard behaviour that was already right, so they pass without the change.

### Skipped

Playwright, the full pytest suite, the whole vitest run and `npm run build` (orchestrator), `tests/engine/`.

### Known limits

- When Ssruu and the real agent are both exhausted, the state cannot always tell a copy from a deal, and a false "Ssruu" is worse, so the plain name stays: in every fact of a later commit of the same use, and,
  when both cards were exhausted in one commit, in its `effect` fact (it names only the player it helps). The `ability_used` note of that commit names its own user, so there the copy keeps its name.
- An agent that records neither a note nor an effect, used through an offer (Suffi An), still reads "Ssruu is now exhausted" without the copied name. Recording new events is out of scope.
- "used a component" stays for `component-action` sent without an id and with no public trace, "State updated" for an entry without facts.
- Other solution considered: record the user in every faction note. More exact for later steps, but it touches every agent module.

### Attempt 2 - reviews

1. **Only a real use gets `via`.** `_USE_FACTS`: `ability_used`, `effect`, `laws_blanked`, `commodities_as_tg`, `card_reveal_source` (plus `queued_played`, whose player is the user). `offer_lapsed` never gets it;
   `card_reveal_source` only when Ssruu was exhausted in the same commit.
2. **Both cards exhausted in one commit.** An `ability_used` note is told apart by its player; an `effect` is not, because its player is the one it helps, so it stays plain. Pinned by a test, known limit corrected above.
3. **Proxies once per commit.** `_borrowed_texts` replaces `_borrowed_from`; the facts, the relic label and the headline read the same map.
4. `leaderUse` takes the use of the exhausted leader first (`via`, or the id in `value`), then any use (old entries have no `via`).
5. The reveal source goes through `component()`, without a new branch. `revealSource` stays for `CardRevealBanner`, which needs a plain string.
6. The six spelled-out strategy cards use `strategyCard`.

Left as told: Suffi An copied through an offer, the role of the hover element, re-rendering of the rows, memoizing `hintFor`.

**New tests** (`tests/factions/test_yssaril.py`): `test_feed_lapsed_offer_is_no_use_of_ssruu`, `test_feed_reveal_source_names_ssruu_only_when_used_now`, `test_feed_copy_and_the_agent_itself_in_one_commit`,
`test_feed_reads_the_proxies_once_per_commit`. Guard: a copied reveal source, "the exhausted leader is headed by its own use".

**Anti-vacuity** (each change undone alone, then restored):

- `offer_lapsed` counted as a use: the lapsed test, `'yssarilagent' != None`.
- Later-step rule allowed for the reveal source: the reveal test, `'yssarilagent' != None`.
- Both cards, always plain / any fact type: the one-commit test failed both ways, `None != 'yssarilagent'` and `'yssarilagent' != None`.
- Proxies built per fact: the once-per-commit test, `'p1' != 'p2'`.
- `leaderUse` takes the first use: "Jace used Viscount Unlenn" instead of "Kyver used Ssruu (as Captain Mendosa)". Reveal source without `via`: `"Ssruu (as Captain Mendosa)" has no description`.
- Point 6 changes no behaviour; the guard already covers those lines.

**QA** (once at the end, `-n 4`): the ticket's pytest files 311 passed; `ruff` and `mypy src tests` clean; `tsc` and `eslint` clean; `vitest` `AP` 403 passed.
Not repeated: the wider runs of attempt 1 (77 older feed test files, `game-shell` + `agenda` + `cards`). `tests/test_pax_literal_guard.py` passed during the work.

### Closing (orchestrator, 2026-12-25)

- Reviews on Muse Ember: round 1 one APPROVE, one CHANGES_REQUESTED (an offer that lapsed could say Ssruu; the code review and the orchestrator missed it), round 2 both APPROVE.
- QA: pytest 311 passed, ruff and mypy clean, tsc and eslint clean, vitest ActivityPanel 403 passed. Full pytest and full vitest run before the merge into main. Not run: Playwright.
