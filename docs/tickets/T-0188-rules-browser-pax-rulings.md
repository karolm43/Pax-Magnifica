---
id: T-0188
title: Rules browser shows the PAX rulings in a PAX game
status: done
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

A player opening Rules in a PAX 1.0 game (or with PAX on in the main menu) reads the PAX rulings in the same
pages and the same style as the official tirules: on "Relics" the PAX relics show their PAX rulings, marked with
the PAX mark; relics PAX did not change keep the official text. In an official game nothing changes.

## Context

- User request 2026-12-07: PAX rulings must be visible in Rules, same style as the rest.
- PAX corpus: `docs/rules_pax/` (`README.md` format; `C_relics.md` first file). Each point has a class tag
  (`[A]`/`[B]`/`[C]`/`[U]`, `[C?]` = not in force) and a `src:` line — **internal metadata, not shown to players**.
- Rules browser backend: `src/config.py:24` `RULES_DIR`, `src/core/rules_content.py` (`load_index`,
  `load_topic`), `src/api/routers/rules.py:31-48`. Frontend: `frontend/src/domains/rules/` (`MarkdownView.tsx`).
- PAX on/off source in the frontend: running game `isPaxGame` (`frontend/src/entities/data/officialSources.ts`),
  outside a game the same pattern as the Components library PAX chip (T-0182, `paxDefault`).
- Mark: `frontend/src/shared/ui/PaxCardMark` look (`PaxIcon` on the gold disc) — reuse, no new design.

## Steps

1. `src/core/rules_content.py` — `load_topic(rules_dir, slug, pax_dir=None)`: when a PAX file with the same slug
   exists, a `##` card heading present in the PAX file replaces the official section of that heading (PAX cards
   the official file lacks are appended in the PAX file's order); strip class tags and `src:` lines; drop
   `[C?]` points, `## Open questions` and `## Implementation gaps`; mark replaced/added headings as PAX in the
   returned structure. Pure function, no HTTP.
2. `src/api/routers/rules.py` — `?content_set=pax-1.0` on the topic (and index, if it lists headings) route;
   `config.RULES_PAX_DIR`.
3. Frontend Rules screen — passes the content set (game: from the game document; menu: a PAX chip like the
   library, initial `paxDefault`); a PAX heading renders the PAX mark next to it (same placement as card titles).
4. Tests: `tests/test_rules_content.py` (merge, stripping, `[C?]` dropped, official untouched without PAX);
   API test for the param; vitest for the PAX mark on a PAX heading and no mark in an official topic.

## Done when

- "Relics" in a PAX game shows the PAX rulings with marks; the official game shows the official page unchanged.
- No class tag, `src:` line or open question is visible to players.

## QA

```bash
uv run pytest -q tests/test_rules_content.py tests/test_actor_guard.py
uv run ruff check src/core/rules_content.py src/api/routers/rules.py src/config.py
uv run mypy src/core/rules_content.py src/api/routers/rules.py src/config.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/rules
```

## Out of scope

- Writing rulings (`docs/rules_pax/**` content), `docs/rules_tirules/**`.

## Result

**Backend**

- `src/core/rules_content.py` — `PaxHeadingMark`, `TopicContent.pax_headings`, and the pure
  overlay: `_split_sections` / `_strip_pax_body` / `_pax_sections` / `_merge_with_pax` /
  `_pax_only_topic`, plus `list_pax_topic_slugs`. `load_topic(rules_dir, slug, pax_dir=None)`
  replaces a `##` heading present in the PAX file, appends PAX-only headings in PAX order and
  keeps everything else official; class tags and `src:` lines are stripped, `[C?]` points and
  `## Open questions` / `## Implementation gaps` are dropped. `load_index(rules_dir, pax_dir=None)`
  adds PAX-only topics (`R_absol_rules`). No `pax_dir` ⇒ the dump file verbatim.
  Heading matching normalises typographic dashes/quotes and a leading "The"
  (`Nano–Forge`↔`Nano-Forge`, `The Quantumcore`↔`Quantumcore`).
  A section whose in-force points are all the `[A] All official rulings apply unchanged …`
  carry-over (`PAX_CARRY_OVER_RE`) replaces nothing and gets no mark (decision 2);
  `Serves:` and `Official rulings dropped:` paragraphs are stripped with their wrapped
  second line (`_PAX_METADATA_RE`, decision 3).
- `src/config.py` — `RULES_PAX_DIR`.
- `src/api/routers/rules.py` — `?content_set=` on both routes (`official`/absent = dump,
  `pax-1.0` = overlay, anything else 422 via `variants.validate_content_set`).
- `src/api/schemas/common.py` — `PaxHeadingDTO`, `TopicContentDTO.pax_headings`.

**Frontend**

- `domains/rules/types.ts` — `PaxHeading`, `TopicContent.paxHeadings`.
- `hooks/useRulesIndex.ts`, `hooks/useTopicContent.ts` — content set in the URL and the query key.
- `components/PaxHeadingMark.tsx` (new) — `PaxCardMark` when the heading's first `card` source
  resolves to a PAX variant entry, otherwise `PaxIcon` alone (no new artwork, placement only).
- `components/MarkdownView.tsx` — `h2` renderer appends the mark for a listed heading.
- `components/TopicContentPanel.tsx` — passes `paxHeadings`.
- `RulesBrowserPage.tsx` — `?from=game` → PAX from the game document (`isPaxGame`) with the game's
  variant data loaded by the screen itself; menu → a PAX chip like the library, initial `paxDefault`,
  variant data hook called unconditionally.
- `shared/ui/HeaderGameControls.tsx` — the Rules button now passes the current game id.
- `domains/rules/topicHref.ts` (new) — in-page links keep `?from` and `?game`.
- `components/AttributionNotice.tsx` — second quiet line for pages with PAX rulings.

**Tests**

- `tests/test_rules_content.py` (new, 28) — merge/replace/append, carry-over only vs mixed sections,
  official file untouched, unicode and "The" heading matching, tag/`src:`/`[C?]`/`Serves:`/
  `Official rulings dropped:`/`Reasoning:`/`T-####` stripping, marks + card ids, PAX-only topic,
  index, slug validation (README, traversal).
- `tests/test_rules_api.py` (new, 10) — both routes with/without `content_set`, 422, 404 (topic and
  corpus notes), a carry-over card unmarked through the API.
- `frontend/src/domains/rules/components/PaxHeadingMark.test.tsx` (new, 5) — card mark on a PAX
  heading, icon for a card-less section, no mark in an official topic.
- `frontend/src/domains/rules/RulesBrowserPage.test.tsx` (new, 5) — see review fix 10.

**QA (all run in this session)**

- `uv run pytest -q tests/test_rules_content.py tests/test_rules_api.py tests/test_actor_guard.py tests/test_tickets.py` → 363 passed (after the decisions; 361 before them).
- `uv run pytest -q tests/test_rules_content.py tests/test_actor_guard.py tests/test_tickets.py` → passed (same set plus the API file).
- `uv run pytest -q tests/test_bundle.py tests/test_config.py tests/test_http_audit.py tests/test_locality_guard.py tests/test_audit_locality.py tests/test_no_hardcoded_data_guard.py` → 46 passed.
- `uv run ruff check` on `src/core/rules_content.py src/api/routers/rules.py src/config.py
  src/api/schemas/common.py tests/test_rules_content.py tests/test_rules_api.py` → clean.
- `uv run mypy` on the same files → clean.
- `frontend`: `npx tsc --noEmit -p tsconfig.app.json` → clean; `npx eslint` on every changed frontend
  file → clean; `npx vitest --run src/domains/rules` → 16 passed; `npm run build` → built (before the
  decisions; the frontend did not change after them, so the build was not repeated).

**Decisions 2026-12-07**

- Carry-over sections do not replace. A PAX section whose every in-force point is the
  `[A] All official rulings apply unchanged …` carry-over (detected by the single constant
  `PAX_CARRY_OVER_RE`) leaves the official section as it is today, with no PAX mark; any other
  in-force point makes the section replace and get the mark. Effect on the corpus: `Book of
  Latvinia` and `Circlet of the Void` keep the dump text and lose their mark (28 marks → 26); a
  changed relic (`Dominus Orb`) still shows the PAX text with its mark. Tests:
  `test_pax_carry_over_section_keeps_the_official_text_unmarked`,
  `test_pax_section_with_its_own_ruling_replaces_a_card_it_did_not_change`.
- Internal notes are stripped. `src:` lines were already removed; now paragraphs starting with
  `Serves:` and `Official rulings dropped:` go too, with their wrapped second line
  (`_PAX_METADATA_RE`). Tests: `test_pax_metadata_is_stripped`,
  `test_pax_internal_note_paragraphs_are_stripped`.

**Skipped / notes**

- No live browser check and no live backend run (a server on :8000 would be killed/owned by another
  session); the route is covered through `TestClient`. A running backend must be restarted: the routes
  changed (new query parameter, new `pax_headings` field in the DTO).
- `Metali Void Armaments` still carries an `[A]` point reading "the `C_relics.md#…` heading is empty
  and the card is unchanged, so nothing is carried" — it is not the named carry-over pattern and that
  section also has a `[C]`, so it replaces; say if that phrasing should join the carry-over pattern.

### Review fixes

All ten reviewer findings applied; the ticket is still `review`, nothing committed.

1. **Carry-over in a mixed section.** A carry-over point is now dropped from the section body and the
   section keeps the official rulings: official body first, then the PAX points that add something,
   heading marked PAX (`## Neuraloop`, `## The Silver Flame`, `## The Triad`, `## Metali Void
   Shielding`, `## Metali Void Armaments`). A section whose only in-force points are carry-over still
   leaves the official section untouched and unmarked (`Book of Latvinia`, `Circlet of the Void`).
   A section with no carry-over point replaces as before (`Dominus Orb`). `docs/rules_pax/C_relics.md`
   line 332 rewritten to `- [A] All official rulings apply unchanged.` (src line kept), so one pattern
   covers the corpus. Tests: `test_pax_carry_over_point_does_not_hide_the_official_rulings`,
   `test_pax_carry_over_rules_for_a_synthetic_corpus` (both cases on a synthetic corpus),
   `test_pax_page_has_no_leftover_working_notes`.
2. **Internal reasoning.** `Reasoning: …` tails are cut from points (`_PAX_REASONING_RE`), a whole
   `Reasoning:` paragraph is dropped with `Serves:` / `Official rulings dropped:`
   (`_PAX_METADATA_RE`), and a leftover `T-\d{4}` token is scrubbed (`_TICKET_ID_RE`). Tests:
   `test_pax_ticket_ids_never_reach_a_player` (real corpus, both pages),
   `test_pax_internal_note_paragraphs_are_stripped`.
3. **Game screen loads the variant data itself.** `GameRulesScreen` uses `useGameDocument(gameId)`
   (web-data + `variant-data`, applied to the shared module), so a cold `/rules?from=game` has the
   card mark and the PAX card popovers. Covered by the "reads the running game's content set and its
   variant data" test (asserts `variantEntry` after a cold render).
4. **Menu chip.** `useContentSetVariantData(pax)` is called unconditionally, like
   `ComponentsLibrary.tsx`: turning PAX off clears the payload. Covered by the chip test (payload
   defined with PAX on, `undefined` after turning it off).
5. **Game id survives in-page navigation.** New `domains/rules/topicHref.ts` (`?from` + `?game`),
   used by `TopicIndexPanel` and `InternalLink`. Tests: "keeps the game in the index links",
   "keeps the game in an in-topic link".
6. **PAX slug validation.** `_pax_topic_path` accepts only slugs of `list_pax_topic_slugs`, so
   `README`/`SOURCE_absol_faq` and traversal slugs are 404; `load_topic` docstring corrected. Tests:
   `test_pax_files_that_are_not_topics_are_rejected`, `test_pax_corpus_notes_are_not_topics` (API).
7. **No literal content set in the router.** `_pax_dir` compares `resolved != variants.OFFICIAL`.
8. **Attribution.** `AttributionNotice` takes `pax` and adds the line "Sections marked with the PAX
   symbol are Custodian Engine's own PAX 1.0 rulings."; shown when the open topic has PAX sections
   (merged page or the PAX-only topic), the dump credit stays above it. Test: "credits the PAX rulings
   next to the dump attribution".
9. (PROGRESS — orchestrator's.)
10. **RulesBrowserPage tests** (`frontend/src/domains/rules/RulesBrowserPage.test.tsx`, 5 cases):
    game content set, attribution line, menu chip on/off (payload cleared), index link and in-topic
    link keep `?from=game&game=…`; links queried by ARIA role.

**QA after the review fixes**

- `uv run pytest -q tests/test_rules_content.py tests/test_rules_api.py tests/test_actor_guard.py` → **366 passed**;
  with `tests/test_tickets.py` the same run was **369 passed** at the time.
- `tests/test_tickets.py` currently fails on **`T-0051-dice-roll-without-a-hitch.md`** (two `## Result` headings,
  modified by a parallel session) — not this ticket; `_ticket_errors(T-0188)` is empty.
- `uv run pytest -q tests/test_bundle.py tests/test_config.py tests/test_http_audit.py tests/test_locality_guard.py tests/test_audit_locality.py tests/test_no_hardcoded_data_guard.py` → **46 passed**.
- `uv run ruff check` (rules content, router, config, schemas, both rules test files) → clean;
  `uv run mypy` on the same files → clean.
- `frontend`: `npx tsc --noEmit -p tsconfig.app.json` → clean; `npx eslint` on `src/domains/rules`
  and `shared/ui/HeaderGameControls.tsx` → clean; `npx vitest --run src/domains/rules` → **21 passed**
  (4 files); `npm run build` → built.



