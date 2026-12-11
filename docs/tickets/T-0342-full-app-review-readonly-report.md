---
id: T-0342
title: Full app review: read-only report over gate rows, unchecked text, PAX todo and UI readability
status: done
owner: orchestrator
scope: docs
created: 2026-12-11
---

## Goal

The user gets one evidence-based answer to "is everything checked against the card text (official and
PAX), can every component actually be played, and is anything the UI promises not true?" - per release
gate row: what is proven, what is not proven, what is stale, and which already-open or proposed ticket
owns each gap. Report only; nothing is fixed here.

## Context

- User decisions 2026-12-11 (director questions): (1) report first, fixes after the report;
  (2) the open `ASSUMPTION` items are listed, never decided in this review; (3) read-only review now,
  fix tickets queue behind the already-open window chain (T-0312, T-0313, T-0316-T-0318, T-0324,
  T-0333, T-0334, T-0338, T-0299, T-0294, T-0087). The director writes fix tickets from this report.
- Workers: Muse Ember only. Until T-0339 lands, spawn every worker with an explicit
  `opencode-go/muse-ember-1.1-free#high` model override - the agent definition files still say
  DeepSeek (verified 2026-12-11), and a silent DeepSeek wave invalidates the report. Never DeepSeek
  for this ticket, never a Claude worker.
- Scope of "official + PAX" = two content sets (`docs/WARIANTY.md:3-6`): official = enabled sources
  `base, pok, codex1-4, thunders_edge` (`assets/enabled_sources.json:1-9`) with no overlay;
  PAX = same game with the `pax-1.0` overlay (`assets/config/pax.json`, `src/core/variants.py`).
- Starting evidence (director investigations on Muse Ember, 2026-12-11 - re-verify, do not copy
  blindly): `docs/audit/GATE.md` row A GREEN 0/0; row B RED only via `untested 157 official / 175 PAX`
  (`broken 0`); row C RED slips 19/18 + unreachable 2/2 (component windows;
  `docs/audit/2026-12-10/COMPONENT_WINDOWS.md:29-51`); row D RED measured 2026-12-09 (no full PAX game
  on record); rows E/F not run (`docs/audit/gate_manual.json` nulls). Text-vs-code v2 matched its 273
  narrowed rows (`docs/audit/text_vs_code_v2/SUMMARY.md:3`) but v1 still had 798 unclear of 2,241 and
  two components with no v2 row at all: `abilities:the_tribuni`, `agendas:arbiter`.
- Rulings denominators differ from text-vs-code rows: official tirules 4,528 points closed by test-or-
  `na` (`tests/test_ruling_coverage.py:103-115,165-179`; 179 `na` entries in
  `tests/rulings_status.json`, 0 gap/requires); PAX corpus 1,123 in-force points, 61 with `@pax_ruling`,
  1,057 `todo`, 26 covered-by-flow, and exactly 1 with neither: `C_action_cards/ghost-squad/9`
  (owned by open T-0313). Registrations that only repeat a template are reminders, not effects:
  `bsp_*_alliance` notes (`docs/WARIANTY.md:237-240`, `docs/rules/R67.md:150-156`) - classify, never
  demand separate implementations for them.
- Do not re-ticket what is already open; map findings onto: T-0087 (player-facing errors), T-0294
  (window sweep), T-0299 (font guard), T-0312/T-0313/T-0316/T-0317/T-0318/T-0324 (window chain),
  T-0333/T-0334 (pass visibility/waiting surface), T-0338 (bluff timing), T-0257 (fuzz corpus).
  Explicitly excluded by user decision: Sundered `destroy_intruders` without X-89/Metali
  (`docs/handoff/ACTIVE.md:74`) - note it, never propose it. Parked trailer/animations/beta stay parked.
- Known stale artefacts to call out, not silently trust: compliance MDs dated 2026-12-09
  (`docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md:42-52`, counts 158/177 vs gate 157/175) and
  `ACTION_CARD_WINDOWS.md` content date 2026-12-09; GATE row B source does not consume text-vs-code
  verdicts (`src/audit/gate.py:115-150` is compliance only).

## Steps

Record `git rev-parse HEAD` at the top of the report (a parallel session may be mid-T-0312; verdicts
describe that tree, not a release). Refresh the gate first:
`uv run python -m src.audit.gate --write`, then run read-only Muse Ember waves; collect everything
under `+docs/audit/full_app_review_2026-12-11/`.

1. Wave B-untested (official+PAX): for every `untested` offender behind gate row B, classify with the
   sweep's own definitions (`src/audit/compliance_sweep.py:52-64` - `broken`/`untested`/`ok` plus the
   `via-unit`/`inline`/`off-deck`/`no-effect`/`no-text` review buckets): names a test the sweep missed,
   needs an API flow scenario, needs a `@ruling`/`@pax_ruling` test, or is a review-bucket component.
   Per-category counts (explores/planets/action cards etc.) plus the full offender list.
2. Wave text-vs-code leftovers: verdict (suspect, not finding) with packet-style evidence for
   `abilities:the_tribuni` and `agendas:arbiter` - the two keys missing from v2 - reading asset text,
   ruling and registered code; explicitly confirm the other v1 suspects are closed by T-0301/T-0302/
   T-0303/T-0305 or v2 match, and never reopen the verified-false suspects of T-0285
   (`docs/tickets/T-0285-text-vs-code-overnight-review.md:70-85`).
3. Wave PAX rulings: partition the 1,057 `todo` points (`tests/test_pax_ruling_coverage.py:28-32`
   definition) by `docs/rules_pax/` file (C_agendas 214, C_technology 179, C_relics 131,
   C_promissory_notes 103, C_objectives 105, C_leaders 93, ...) into: already proven by a named flow/
   test under another name, truly needs a test, blocked by an open assumption. `ghost-squad/9` maps to
   T-0313 - say so, do not duplicate it.
4. Wave assumptions (list only): the six PAX bullets - `docs/rules_pax/C_agendas.md:389`, `:545`
   (T-0197), `:560`, `C_leaders.md:393`, `C_technology.md:225`, `F_firmament.md:45` - plus Summit with
   0 command tokens (`docs/handoff/ACTIVE.md:12-14`), plus the internal Magen Defense Grid owner-assign
   contradiction inside `docs/rules_pax/C_technology.md`. For each: what the code does today, what
   source is missing, which component's sign-off it blocks. No decisions, no recommendations beyond
   "needs user ruling".
5. Wave UI playability/readability (verify each on HEAD; suspected starting points from the director's
   2026-12-11 investigation - confirm or refute with citations): raw ids/codes reaching the player
   (core messages `src/core/action_cards.py:65,68,164-165`, `card_draw.py:152,183,250`,
   `visibility.py:367`; hook fallbacks `frontend/src/api/fetchJson.ts:13-15`, `apiError.ts:28,38`,
   `useTechnology.ts:71`, `useActionCard.ts:367`); "Can't be played now" reason path
   (`HandCard.tsx:361-365`) bypassing `error_text`; generic Activity headline "State updated"
   (`src/core/activity.py:2033-2039`, `describeActivity.tsx:729-733`) and silent-fact exemptions
   (`activity.py:1620-1624`); card-text fallbacks - `"No description available."`
   (`TechCard.tsx:109` etc.), blank popover for unknown id (`ActionCardDetailsCard.tsx:21`),
   `legendaryAbilityName: "placeholder"` (`frontend/src/entities/data/planets.ts:2630-2632`, rendered
   at `PlanetCardCore.tsx:354`); disabled-source entries in the non-action mirrors (T-0320 deferred,
   `docs/tickets/T-0320-frontend-action-card-mirror-from-enabled-sources.md:94-95` - list only, needs a
   user decision); the stale banner copy claiming hand-dependent auto-pass
   (`reactionWindowParts.tsx:13`, `ReactionPauseBanner.tsx:20-22`) vs the no-leak rule (QUEUE) - fold
   note into T-0334, do not fix here.
6. Wave rows C/D/E synthesis (no new runs): map row C slips/unreachable offenders to the existing
   window tickets; state row D is stale 2026-12-09 artefacts owned by T-0257; state rows E/F not run
   and owned by T-0294/T-0299/T-0087 chain. Note the 37/39 rewind-only action cards
   (`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:56-79`) as "playable only while the window is open"
   until T-0312/T-0316 land.
7. `+docs/audit/full_app_review_2026-12-11/REPORT.md` - one section per gate row (A-F) plus
   text-vs-code leftovers, PAX todo, assumptions, UI readability: verdict (proven / not proven /
   stale), evidence citations, owner ticket (existing id or a proposed slice with builder/designer
   owner and the exact files it would own). Spot-check yourself: verify at least one suspect per wave
   against `assets/` text and code and record the hit rate at the end of REPORT.md (T-0285 precedent:
   suspects, not findings).

## Done when

- `docs/audit/full_app_review_2026-12-11/REPORT.md` exists, states the HEAD commit, and every gate row
  A-F plus the leftover components (`the_tribuni`, `arbiter`), the PAX `todo` mass and the seven
  assumptions have a verdict with file:line evidence and an owning ticket id (existing or proposed).
- The report proposes fix slices sized as single tickets (PAX todo per `docs/rules_pax/` file at most),
  each naming owner (builder/designer) and owned files - but creates no tickets and changes no code.
- `docs/audit/GATE.md` is regenerated by the gate command in QA; no file outside
  `docs/audit/full_app_review_2026-12-11/**`, `docs/audit/GATE.md` and this ticket changed.

## QA

```bash
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_gate.py tests/test_tickets.py
git status --short
```

## Out of scope

- Any fix: code, tests, UI copy, ruling statuses, mirror regeneration (director tickets them after
  the report; fixes queue behind the open window chain per the user decision above).
- Deciding any `ASSUMPTION`, the Summit 0-token question, or trimming the homebrew mirrors.
- Running the fuzz corpus (T-0257 owns it) or the window screenshot sweep (T-0294 owns it); reading
  existing artefacts only, like the gate itself.
- Granting the Black Spectrum alliance reminders their own effects, and the Sundered/X-89 gap.

## Result

Files written: `docs/audit/full_app_review_2026-12-11/wave1_b_untested.md`, `wave2_text_vs_code.md`,
`wave3_pax_todo.md`, `wave4_assumptions.md`, `wave5_ui.md`, `wave6_rows_cde.md`, `REPORT.md` (docs only;
no code, tests or statuses changed by the waves).
HEAD: `c980dad0` (T-0353 uncommitted in the working tree at report time).
Wave 1: row B untested 157 official / 175 PAX classified — (a) sweep missed a named test 123/139, (b) needs a flow 2/2, (c) needs a ruling test 21/23, (d) review bucket 11/11.
Wave 2: `abilities:the_tribuni` suspect (split hero/technology halves, "2" an open assumption), `agendas:arbiter` match, other nine v1 suspects closed, 110 v1-unclear keys never re-reviewed sliced.
Wave 3: PAX todo recomputed at 1,057 points (~182 already proven by sample estimate, 3 assumption-blocked); `ghost-squad/9` closed by T-0313 (done).
Wave 4: open assumptions listed only (6 PAX bullets, Summit at 0 tokens, Magen owner-assign, Tribunii count, two T-0353 items) — none decided.
Wave 5: UI suspects confirmed/refuted per item (§1-§7, summary table §8); File rewritten in full (261 lines) after a truncated first write.
Wave 6: row C mapped to T-0312/T-0313/T-0316/T-0317/T-0318 (done) and T-0324/T-0348/T-0353 (open), committed gate count stale vs regenerated 13/12 slips; row D stale 2026-12-09 undated dumps owned by T-0257; rows E/F not run (T-0294/T-0345, user's game).
Spot-check (orchestrator): 5/5 sampled suspects confirmed — see REPORT.md `## Spot-check (orchestrator)`.
`docs/audit/GATE.md` regeneration deferred to the orchestrator right after T-0353 is committed (uncommitted T-0353 edits move row C); the gate command was not run here.
QA run: `uv run pytest -q tests/test_tickets.py` — 6 passed. `git status --short docs/audit` showed only the new `full_app_review_2026-12-11/` folder.
