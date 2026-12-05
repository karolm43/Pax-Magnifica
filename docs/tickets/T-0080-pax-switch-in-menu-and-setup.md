---
id: T-0080
title: PAX switch replaces the variant settings in the menu and game setup
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

The player no longer sees the eight variant switches. The start screen has a plain "Expansions (DLC)" entry with
one PAX on/off switch that sets the default for new games. Creating a game shows the PAX switch and, when PAX is
on, the Shard of the Throne copies (1-3, default 3). In the lobby and in the game everyone sees a PAX badge when
the game is PAX. A PAX card that is not automated yet carries a small "not automated yet" marker. This ticket
delivers a working, plain interface; the look comes in T-0081.

## Context

- Rules: `docs/rules/R67.md` §67.1, §67.4. Decisions: `docs/plans/pax-dodatek-plan.md` "Potwierdzone" (2026-12-05).
- Backend contract from T-0075 (read its `## Result`): `/game/new` takes `pax: bool`, `pax_shard_copies: 1-3`;
  state has `decks.content_set`, `decks.pax_shard_copies`. `pax_status` per card from T-0078 (if T-0078 is not
  done yet, leave the marker wired to an optional field and say so).
- Current UI facts: Settings ▸ Variants tab `frontend/src/domains/settings/components/SettingsModal.tsx:159-160,287-308`;
  `frontend/src/entities/data/activeDecks.ts:312-411` (`VARIANT_MODULES`), `frontend/src/entities/data/officialSources.ts:55-96`;
  `frontend/src/api/useNewGame.ts:168-192` (sends `variants`); `frontend/src/state/appStore.ts:79,109-124,789-792`
  (`gameVariants`); start screen `StartScreen.tsx:344-352`; in-game settings `GameMapPage.tsx:306-308`;
  ABS/BSP badges `officialSources.ts:118-124`, `entities/lookup/variantData.ts:118`; plots leak
  `domains/setup/FactionSummary.tsx:483-486`, `factionComponents.ts:289`.
- Conventions: `AGENTS.md` "Frontend conventions" (large clickable chips, `getByRole` in tests, design system
  `frontend/src/ds/`).

## Steps

1. Remove the Variants tab and `VARIANT_MODULES` / `gameVariants`; replace with `paxDefault: boolean` and
   `paxShardCopies: number` in `appStore.ts` (persisted like the old setting; old persisted `gameVariants` ignored).
2. Start screen: an "Expansions (DLC)" button/section with one PAX switch bound to `paxDefault`. Plain markup,
   accessible name "PAX".
3. Game setup (find the wizard/lobby step that creates the game): PAX switch prefilled from `paxDefault`; when on,
   a 1/2/3 chip group for Shard copies. `useNewGame.ts` sends `pax` and `pax_shard_copies`.
4. PAX badge (plain text chip "PAX 1.0") in the lobby and in the game header when `decks.content_set === "pax-1.0"`.
5. ABS/BSP source badges: in a PAX game every card whose PAX version differs from the official one (choice A or B in
   `assets/config/pax.json`) gets a small corner mark — for now a plain text "PAX" placeholder in one shared component
   (e.g. `PaxCardMark`) that T-0081 swaps for the SVG icon. Cards kept official (choice O) get no mark. Nothing in an
   official game.
   "Not automated yet" marker on cards whose `pax_status` is `text-only`.
6. Plots: the BSP plots show only in a PAX game.
7. Tests (vitest, `getByRole`): start-screen switch toggles the default; setup sends `pax` + copies; the Shard chips
   appear only with PAX on; badge renders only for PAX games; Variants tab is gone. Update
   `officialSources.test.ts` and any test that referenced `VARIANT_MODULES`.

## Done when

- No variant switch anywhere in the UI; PAX can be switched in the menu and at game creation.
- A PAX game shows the badge for every player; an official game shows nothing PAX-related.
- vitest, tsc, eslint and build green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/settings src/entities/data src/api/useNewGame.ts src/state/appStore.ts src/domains/setup
npx vitest --run src
npm run build
```

## Out of scope

- Visual design, animation, the DLC tile artwork (T-0081, designer).
- Backend code, `docs/rules/*`.

## Result

**Status: review.** The eight variant switches are gone. PAX is one plain switch in the
menu ("Expansions (DLC)"), one in game creation (with Shard copies 1-3), a "PAX 1.0"
badge in the setup and the game header, and a plain "PAX" corner mark on changed cards.

Changed files (all `frontend/src/` unless noted):
- `state/appStore.ts`: removed `gameVariants`/`defaultVariantIds`; added persisted
  `paxDefault` (default false) and `paxShardCopies` (1-3, default 3) with
  `resolvePaxShardCopies`; old stored `gameVariants` is ignored.
- `api/useNewGame.ts`: `NewGameRequest` drops `agenda_deck`, gains `pax` and
  `pax_shard_copies`; `createNewGame` merges the menu default with the wizard choice and
  no longer sends `variants`.
- `api/usePlayerData.ts`: `/variant-data` keyed by PAX on/off (`cardPool.variants`)
  instead of the removed module list.
- `entities/data/officialSources.ts`: dropped `variantModules`, `defaultVariantIds`,
  `toggleVariant`, `gameVariantIds`, `selectedModulesReplace` and the static module
  badges; added `PAX_CONTENT_SET` + `isPaxGame(cardPool)`; `fanSourceBadge` now reads the
  backend `/variant-data` badges only.
- `entities/data/officialSources.test.ts`: rewritten (the four removed-module tests are
  gone) around `isPaxGame`, official sources, errata overlay and backend decks.
- `entities/data/types.ts`: `cardPool.variants` documented as the content set.
- `domains/settings/components/SettingsModal.tsx`: Variants tab and panel removed;
  test asserts the tab is gone.
- `pages/MainMenu.tsx` + `.module.css` + test: "Expansions (DLC)" section with one
  switch, accessible name "PAX", bound to `paxDefault`.
- `domains/setup/useSetupStore.ts`: `pax`/`paxShardCopies` (prefilled from the menu
  default on init/reset), `setPax`/`setPaxShardCopies`; `toNewGameRequest` now carries
  `pax` and (when on) `pax_shard_copies`.
- `domains/setup/SetupWizard.tsx`: passes the store's PAX choice to `/game/new`.
- `domains/setup/trainingGame.ts`: training games stay official.
- `domains/setup/steps/Step_Players.tsx` + `.module.css` + test: "Expansions (DLC)"
  section with the PAX switch (guest-disabled) and the 1/2/3 Shard chip group; PAX badge
  in the lobby bar (host only before the game exists).
- `domains/setup/FactionSummary.tsx`, `steps/Step_Faction.tsx`,
  `domains/setup/factionComponents.ts`: BSP plots follow the setup's PAX flag instead of
  `selectedModulesReplace`.
- `shared/ui/PaxBadge.tsx` (+CSS, test): "PAX 1.0" chip.
- `pages/GameMapPage.tsx`: the badge in the game header for every viewer when
  `isPaxGame(data.cardPool)`.
- `shared/ui/PaxCardMark.tsx` (+CSS, test): the shared corner mark; renders only when
  `/variant-data` has an entry for that card (PAX game + card differs), and adds
  "· not automated" when the optional entry field `pax_status === "text-only"`.
- Card surfaces wired to the mark: `CardPoolBrowser` (agenda/action/objective/secret/
  relic/explore pools via a new `paxCategory` on `PoolEntry`), `AgendaCard`,
  `PromissoryNoteCard`, `LawCard`, `GameStateAgenda`.

QA (run in this session, from `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` — **No errors found**.
- `npx eslint src/domains/settings src/entities/data src/api/useNewGame.ts src/state/appStore.ts src/domains/setup`
  plus every other changed file — **clean (no output)**.
- `npx vitest --run src` — **246 files, 1653 tests passed** (was 4 red in
  `officialSources.test.ts` before this ticket).
- `npm run build` — **built successfully** (only the pre-existing chunk-size warning).

Skipped: backend QA (scope is `frontend/src/**` only); `tests/test_active_decks_sync.py`
was not changed because `scripts/gen_active_decks.py` (outside this ticket's scope) still
emits the now-unused empty `VARIANT_MODULES` block.

Open questions / known gaps:
- The frontend never receives `decks.content_set` directly; the web-data contract exposes
  it as `cardPool.variants === ["pax-1.0"]` (`src/api/web_objectives.py`). The badge and
  `/variant-data` use that signal.
- `pax_status` does not exist yet (T-0078). `PaxCardMark` reads the optional
  `pax_status` field and only shows "not automated" for `"text-only"`; until T-0078 lands
  every PAX mark is the plain "PAX" chip.
- The lobby draft (`/lobby/draft`) has no PAX field, so before the game is created only
  the host sees the PAX badge; guests get it in the game header once the game exists.
  Cross-client pre-game visibility needs a backend lobby field (out of scope).
- Card marks are wired to the surfaces that already showed ABS/BSP source badges. Tech/
  unit/relic detail cards outside those surfaces do not show the mark yet; T-0081 can
  centralise it with the icon.

Orchestrator verification 2026-12-05: full non-engine pytest 6400 passed / 112 skipped; arena+greedy+legal_cache+bot_runner 75 passed; mypy src tests clean; ruff src tests clean; frontend tsc clean, vitest 1653 passed. Reviewer findings on T-0075 fixed in the second pass.
