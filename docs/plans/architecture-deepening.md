# Architecture deepening programme

Status: **agreed** (director, 2026-12-20). Source: architecture review of the hot spots in the last ~800 commits.
Vocabulary: module, interface, implementation, depth, seam, adapter, leverage, locality (`.agents/skills/codebase-design`).
Domain terms: `GLOSSARY.md`.

## User goal (2026-12-20)

"A verified, rules-compliant, comfortable TI4 app." The user does not care how we get there. **Technical decisions
are delegated to the director** (user decision 2026-12-20); the user is asked only about rules and about how the game
should behave and look. Most visible pain today: **uncomfortable UI** and **wrong / empty data on screen**.
This programme removes whole bug classes; it does not replace finding bugs (T-0257 night run, user playtests, GATE
rows D and F) - both run side by side. UI comfort work is **out of scope** of this programme (user decision
2026-12-20: not now).

## Programme decisions

- One spec for all nine candidates; each candidate is one phase.
- Phase order (re-ranked by the user's pain, 2026-12-20): **01 Activity facts ∥ 09 component conformance** (parallel
  lanes, disjoint files) → 03 web-data contract → 02 commit labels → 06 production quote → 05 combat module →
  04 timing windows → 07 bot legality → 08 GameState bookkeeping. 01, 03, 02, 06, 05 each remove a "screen shows
  wrong/empty data" class; 09 is the user's rules priority ("the game must be faithful to `docs/rules_tirules/`").
- Why the existing tests miss bugs (explained to the user 2026-12-20): (1) `@ruling`/`@covers` guards check that a
  named test exists with any assert, not what it proves; (2) tests exercise one component on a hand-built board,
  bugs appear in combinations and full games (GATE D red, F not run); (3) backend and frontend are tested
  separately, nothing checks the web-data shape between them; (4) text-vs-code review was a one-off snapshot, not
  pinned to the text version. Phase 09 closes (1) and (4), phase 03 closes (3), T-0257 and the user's playtest
  close (2). The 179 `na` entries in `tests/rulings_status.json` were sampled: physical-component rules, legitimate.
- Tickets are written for one phase at a time, after the previous phase closes.

### Invariant: component text, code and rules stay consistent (user priority)

- Every phase is a pure refactor: no change to game behaviour. A phase ticket is not done until these are green:
  `uv run python -m tests.rulings <touched faction/mechanic>`, `tests/test_ruling_coverage.py`,
  `tests/factions/test_flow_coverage.py`, `tests/test_timing_reach.py`, `uv run python -m src.audit`, and the
  `docs/audit/GATE.md` rows the phase touches.
- A mismatch with card text or a ruling found during a refactor is **not** fixed silently inside the phase ticket.
  It gets its own ticket (`owner: rulings` first), following the rule "fix `docs/rules/R<NN>.md` before code".

### Shared: Python → TS contract generator (phases 01, 03)

- In-repo script `scripts/gen_frontend_contracts.py` (no new npm/Python dependency), same pattern as
  `scripts/gen_frontend_mirrors.py` + `tests/test_frontend_mirrors_sync.py`: a guard test fails when the generated
  output is stale.
- Output goes to separate `*.gen.ts` files with a "generated, do not edit" header; the existing modules
  (`boardQueries.ts`, `types.ts`) re-export them so component imports do not change.

## Phase 01 - Activity fact vocabulary has one typed source

Problem: `ActivityFact.type`, `Activity.action` and `detail` are free strings described twice (130-line comment in
`src/core/activity.py:64-194`, TS docs in `boardQueries.ts:675-745`). `describeFact` returns `null` for an unknown
type (`describeActivity.tsx:2890`), so a typo or missing branch silently drops the entry.

Decisions:
- Fact `type` and entry `action` become closed `Literal` sets in core; `ActivityFact` stays one model with optional
  fields. **Wire format unchanged** - stored `activity_json` in saves needs no migration.
- Generated TS unions; `describeFact` and `headlineFor` get exhaustive `never` checks, so a missing branch is a `tsc`
  error. `ActivityKind` TS mirror is generated too.
- Unknown fact at runtime: `console.error` in dev/tests (frontend test fails); production shows a neutral fallback
  line with the fact key instead of `null`.
- Deferred to a later phase: one model per fact type (full discriminated union) and splitting the overloaded
  `detail` string into typed fields (needs a save migration).
- Tests that reach privates (`_destruction_facts`, `_breach_facts`, `_ralnel_facts`) move to `derive_activity`.

### Saves (user decision 2026-12-20)

- Old saves do **not** need to stay loadable for the user. Fuzz (`tests/engine/fuzz.py --from-saves`, corpora under
  `fuzz_reports/`) and the T-0748 visual fixture saves do load saves: a phase that changes the state format either
  adds a `save_migrations.py` step or regenerates those corpora/fixtures, whichever is cheaper.

## Decided by the director (delegated by the user 2026-12-20)

- **Phase 03:** first `gameState`, then `playerData`, then the rest of web-data. Side views (`BattleView`,
  `ProductionView`, `OfferView`, ...) get generated types in the phase that rebuilds their module (05, 06, 04); a
  tail ticket covers the rest. Python `X | None` -> TS `X | null`, everything else required; `tsc` errors on
  `=== undefined` checks are fixed, not silenced. The 3 conditional-key sites always emit the key.
- **Phase 07 (narrowed):** `_release_due` (bot bluff timing) and `_status_scores` dropped. Kept: a public core
  predicate for secondary payability (bot checks `cc_reinf > 0` at `src/engine/legal.py:429-430`; core returns
  True at `src/core/strategic_action.py:925-926` citing 62.15 "empty reinforcements: a token from the command sheet",
  so the game is right and the bot only skips a legal follow - a bot gap, not a game bug; confirm 62.15 in
  `docs/rules/R62.md` when ticketing), and one
  shared vote-rules module in core used by `cast_vote` and the bot's vote enumerator.
- **Phase 02:** `src/core/settle_labels.py` becomes the label vocabulary (each prefix family declared once with
  visible / quiet / god-mode class; `_QUIET_PREFIXES`/`_GODMODE_PREFIXES` in `activity.py` deleted); all producers use
  builders; guard = test-time recorder on `StateService._draft` that fails on an undeclared label.
- **Phase 09 (new) - component conformance module**, placed right after 01: one verdict per component (exists,
  window, test, text pinned, override justified); GATE row B, `compliance_sweep` and guards read it.
  - Text pinning: each component records the hash of its asset text/window/numbers it was last verified against;
    a changed text turns GATE row B red until re-verified (single-component `text_vs_code` packet + approval).
    `text_vs_code` results become a dated GATE artefact.
  - Every `declare_reaction(points=...)` that differs from the text-parsed points needs a registry entry with a
    reason and ruling id. Component id literals in `src/core` (e.g. `SABOTAGE_IDS`, `card_hold.py:35`) are replaced
    by catalog queries under a ratchet.
  - `@ruling` stays a name guard; behaviour is policed by text pinning + review (no docstring migration).

## Phase 03 - web-data contract (open)
## Phase 07 - bot legality reads core (open)
## Phase 02 - commit labels (open)
## Phase 06 - production quote (open)
## Phase 05 - combat module (open)
## Phase 04 - timing windows (open)
## Phase 08 - GameState bookkeeping (open)
## Phase 09 - component conformance (tickets T-0824..T-0828)

Facts (explore 2026-12-20):
- 86 reaction timing overrides; 4 differ from the text-derived points: official `emergency`
  (`src/core/hooks/reactions_combat.py:558-566`), PAX `salvage` (`:1738-1741`), PAX `bribery`
  (`src/core/hooks/reactions_agenda.py:1195-1201`), PAX `confusing` (`:1274-1280`).
- Component id tables in `src/core` (e.g. `card_hold.py:35` `SABOTAGE_IDS`, `reaction_cards.py:177`, `_MJETS`,
  `DIRECT_HIT`, ...) feed import-time registration, so they cannot become runtime catalog queries cheaply.
- `text_vs_code` waves v1-v3 have no text version; v3 is not machine-readable. Assets changed after the reviews
  (`001886a4`, 2026-12-17).

Decisions (director):
- T-0824 `rulings` checks the 4 diverging overrides first (programme invariant: rules before code).
- Overrides that differ from the text carry `reason` + `ruling` at the `declare_reaction` call site (locality);
  a runtime guard fails on an unexplained difference. PAX promissory `window_override` stays out for now.
- Id tables stay literal; a guard pins each table to the catalog ("every copy of the named card is in the table",
  all content sets), and an AST ratchet fails on a new unlisted id table.
- Text pins live in `docs/audit/text_pins.json` and **are** the dated artefact (replaces "text_vs_code summary in the
  gate"). Seed: every component pinned at its current hash as `baseline-2026-12-20`, except components whose asset
  text/window changed after the last review wave (git diff `80eb709f..HEAD -- assets/`) -> `unverified`.
  Compliance sweep reports `text_changed` / `unverified`; GATE row B counts them (official decides, PAX informative).
  Re-pinning: single-component packet -> review -> `--pin <key> --by <ticket|user>`.
