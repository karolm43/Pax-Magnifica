---
id: T-0905
title: Nekro takes its 3 command tokens in a plain window, not in the technology tree
status: done
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

The Nekro Virus cannot research (Propagation: "You cannot research technology. When you would research a technology: Gain 3 command tokens instead."). Today it still gets the
whole technology tree with "pick what you would research", and the pick changes nothing. User decision 2026-12-24: no tree and no pick there. The player sees
"Gain 3 command tokens", pays the cost if there is one, and places the tokens. The tree stays wherever Nekro really gets a technology.

## Context

- Sources: `docs/rules_tirules/F_nekro.md` (Propagation), `docs/rules/R62.md:363` (our summary, says "the player still picks what they would research": this ticket replaces that part),
  `docs/rules_tirules/R_command_tokens.md`.
- Engine: `technology.research_replaced` (PERMIT `technology.research_replaced`) and `apply_research` (`src/core/technology.py`), which fires `TECHNOLOGY_RESEARCH`/WHEN, then
  `FACTION_ABILITY_USED` with `RESEARCH_REPLACED`; Nekro's decision "a pool for each token" follows (`src/core/hooks/factions/nekro.py`, `propagation_inputs`). That decision stays.
- Two places ask for a technology: the Technology card (`src/core/strategy_cards/technology.py`, `_research_with_cost`) and components (`src/core/research_offer.py`, `research_input`
  and `resolve`; Focused Research, Reveal Prototype, frontier cards, agendas). Others call `plan_research` themselves: `src/core/hooks/factions/sardakk.py`,
  `src/core/hooks/agendas_directives.py`, `src/core/hooks/relics_passive.py` (Book of Latvinia has its own path for Nekro already).
- Screen: `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/offers/{ResearchOfferOverlay,TechPickField}.tsx`; the note about Propagation in
  `TechnologyOverlay.tsx`; the Propagation branch of `afterFirstResearch` in `techModel.ts` (T-0878).
- Bots: `src/engine/legal_strategy.py` `research_payloads` lists one move per technology; for Nekro all of them are the same move.

## Steps

1. `docs/rules/R62.md`: correct the Propagation entry first (no pick, user decision 2026-12-24); everything else in it stays.
2. Backend: a replaced research needs no technology. One central path in `src/core/technology.py`, used by the Technology card and by `src/core/research_offer.py`: pay the cost, then the
   same events in the same order, without prerequisites and skips. It asks `research_replaced`, never the faction. First check every listener of `TECHNOLOGY_RESEARCH`/WHEN and of
   `RESEARCH_REPLACED` for a use of the technology id; if one needs it: `status: blocked`, `## Question`.
   - A payload that still names a technology (old draft in a save, a bot) works as before or is read as the new one; it must not fail.
   - `apply_research(force=True)` (ACTION of The Prophet's Tears) is a real research: tree and prerequisites as today.
   - Reveal Prototype is still playable only if there is a unit upgrade it could research (`F_nekro` propagation 4, 4.1).
3. The view says "replaced" with what the window needs: the number of tokens really available (fewer in reinforcements = fewer tokens), the cost, the ways to pay it, discounts.
   No tree in that view.
4. Frontend: one small window in the shell and style of the technology scene (after T-0878), used by the card and by components:
   - primary (and secondary treated as primary): "Gain 3 command tokens" for free, then "Gain 3 more for 6 resources" with the usual payment and Auto, or finish without it;
   - secondary: 1 strategy token and 4 resources for 3 command tokens;
   - Minister of Sciences and other discounts lower the cost as today; with fewer tokens in reinforcements the window says the real number, with 0 it says that nothing is gained.
   It names Propagation as the reason. No placing of tokens here: Nekro's own decision does it afterwards.
5. Remove what is no longer reached: the Propagation note and branch in `TechnologyOverlay.tsx` and `techModel.ts`, with their tests. Do not remove what the forced research still uses.
6. Bots: one move instead of one per technology (`src/engine/legal_strategy.py`, `src/engine/legal.py`).
7. Tests: both researches of the primary, the secondary with its cost, a component (Focused Research), The Prophet's Tears draws a card, fewer tokens left, old payload with a technology,
   save and load with the window open; an API scenario in `tests/factions/test_flows_nekro.py`; the window in vitest.

## Done when

- Nekro never sees the technology tree for a research that Propagation replaces, and still sees it for every gain (Technological Singularity, Galactic Threat, gain cards) and for the
  forced research of The Prophet's Tears.
- Costs, tokens, events and Activity entries are the same as before; every other faction sees no change.
- Every `F_nekro/propagation` ruling test is green without a weaker assertion.
- `## Result` has `### Anti-vacuity` for steps 2 and 4, and screenshots of the primary and the secondary at 1920x1080 and 1366x768.

## QA

```bash
uv run pytest -q -n auto tests/factions/test_nekro.py tests/factions/test_flows_nekro.py tests/factions/test_rulings_nekro.py tests/test_technology.py tests/test_relics.py tests/test_pax_relics_a.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src/domains/technology src/domains/strategy src/domains/offers
```

## Out of scope

- How Nekro gains technologies, the Valefar Assimilators, the decision that places the tokens.
- The technology screen of other factions; the backlog about the second research in one go.

## Result

### Changed files

- `docs/rules/R62.md` — Propagation entry updated first: no pick and no tree, plain window, `replaced`.
- `src/core/technology.py` — `research_with_cost` central paid path (Technology card and `research_offer`), plan-less replaced research, `apply_research(plan=None)`, replaced ability/tokens view helper read from the ability text in `StaticDataRegistry` and capped by reinforcements.
- `src/core/research_offer.py` — `resolve` uses the central path and accepts a replaced payload without a technology; `gain=true` view so gaining a technology keeps the tree; `declined` helper.
- `src/core/strategy_cards/technology.py` — replaced `research_view` (no tree, `replaced={name,tokens}`, cost/payment/discounts), card steps/decline handling, central path for both researches.
- `src/core/hooks/agendas_directives.py` — Wormhole Research gate recognises the replaced answer (no technology pick).
- `src/engine/legal_strategy.py`, `src/engine/legal.py` — bots get one replaced research move instead of one per technology.
- `frontend/src/domains/technology/ReplacedResearchOverlay.tsx` (+ test), `TechnologyOverlay.tsx`, `TechnologyOverlay.module.css`, `techModel.ts` (+ test) — small Propagation window in the Technology scene shell (tokens, cost, payment, Auto, commodities, Doctor Sucaban/Aello discounts, 0 = nothing gained); removed the old Propagation note, branch and parsing.
- `frontend/src/domains/strategy/cards/Technology.tsx` (+ test) — primary free + optional paid second, secondary (and Brilliant as primary) use the replaced window.
- `frontend/src/domains/offers/ResearchOfferOverlay.tsx`, `TechPickField.tsx` — component research offers use the replaced window; gain picks keep the tree.
- `tests/factions/test_nekro.py`, `test_flows_nekro.py`, `test_rulings_nekro.py` — new propagation cases, API primary/secondary scenarios, old payload and save/load checks.
- Screenshots: `frontend/test-results/T-0905/primary-1920x1080.png`, `secondary-1920x1080.png` (1366×768 checked in a temp file only: no scroll overflow; servers stopped).

### Wider checks

- Both primary researches in one window, second costs 6 resources, both events/offers queue, no technology gained: `test_propagation_dwa_badania_primary_z_druga_za_szesc`, `test_propagation_primary_przez_api`.
- Secondary with its own cost (1 strategy token + 4 resources, token returns to reinforcements, Minister of Sciences free): `test_propagation_sekundarna_technology_placi`, `test_propagation_secondary_przez_api`.
- Component research path (Focused Research, trade-goods-only payment): `test_propagation_focused_research_komponent`.
- Old payload naming a technology (card and component offer) still works: `test_propagation_stara_wiadomosc_z_technologia`.
- Save/load with the primary window open, old payload after load: `test_propagation_zapis_i_odczyt_otwartego_okna`.
- Fewer / 0 tokens in reinforcements and Sucaban discount in the view: `test_propagation_widok_mniej_zetonow_koszt_i_znizki`, `test_propagation_mniej_zetonow_w_rezerwie`.
- The Prophet's Tears draws on a replaced research (official WHEN); PAX forced research keeps the tree/gains: `test_propagation_prophets_tears_draws_a_card`, `test_propagation_prophets_tears_reaguje_na_when`, `tests/test_pax_relics_a.py::test_prophets_tears_action_ignores_propagation`.
- Real gains keep the tree; other factions see a change only through the removed `propagation` field: `test_propagation_gain_nadal_ma_drzewo`, `test_propagation_widok_badania_ma_baner`, existing `test_nekro.py` Singularity/Galactic Threat tests, `test_technology.py`, `test_jolnar.py` and `test_flows_jolnar.py` (also run green, 416 passed in the combined targeted run).
- Reveal Prototype playability unchanged (unit upgrade required): `test_reveal_prototype_wymaga_ulepszenia`.
- Bots one move instead of one per technology: `test_propagation_boty_maja_jeden_ruch`.
- Two uses in a row / old Book of Latvinia path: `test_book_of_latvinia_szesc_zetonow`, `test_book_of_latvinia_nekro_must_take_both`.
- Frontend window (no tree, 0 tokens, discounts, second "more" wording, card primary/secondary payloads): `ReplacedResearchOverlay.test.tsx`, `Technology.test.tsx`, `techModel.test.ts`.

### QA outcome

- `uv run pytest -q -n auto tests/factions/test_nekro.py tests/factions/test_flows_nekro.py tests/factions/test_rulings_nekro.py tests/test_technology.py tests/test_relics.py tests/test_pax_relics_a.py tests/test_activity.py tests/test_tickets.py` — **571 passed**.
- `uv run ruff check src tests` — **no issues**.
- `uv run mypy src tests` — **no issues**.
- `npx tsc --noEmit -p tsconfig.app.json` — **no errors**.
- `npx eslint src` — no issues (`npx.cmd eslint src` / `npx --no-install eslint src` exit 0; one bare `npx` invocation hit an npm executable-resolution error in this shell).
- `npx vitest --run src/domains/technology src/domains/strategy src/domains/offers` — **317 passed**.
- Skipped: Playwright suite (per brief: another e2e run uses the machine); 1366×768 look saved only to temp (not in repo); no `tests/engine/` run (not named in `## QA`, though the bot payload logic is covered by `test_propagation_boty_maja_jeden_ruch`).

### Anti-vacuity

- **Step 2 (backend)** — temporarily set `replaced = False` in `technology.research_with_cost`, ran `uv run pytest -q tests/factions/test_nekro.py -k "propagation"`: **3 failed, 11 passed**; failures at `tests/factions/test_nekro.py::test_propagation_dwa_badania_primary_z_druga_za_szesc`, `::test_propagation_stara_wiadomosc_z_technologia`, `::test_propagation_focused_research_komponent`, each `src/core/technology.py:1465: ValueError: Choose a technology to research.` Restored; same command **14 passed**.
- **Step 4 (frontend)** — temporarily made `techModel.ts` parse `replaced: null` (`ANTI-VACUITY TEMP`), ran `npx vitest --run src/domains/technology/ReplacedResearchOverlay.test.tsx src/domains/strategy/cards/Technology.test.tsx`: **7 failed** (`Unable to find … role "dialog" name "Technology research"`, `Unable to find … role "heading" name "Gain 3 command tokens"`, `Nothing is gained`, Sucaban text and button names). Restored; same tests **7 passed**.

### Open questions

- PAX-only research gates outside the ticket scope (`src/core/hooks/agendas_pax.py`, `agendas_pax_5.py`, `factions/deepwrought.py`) still use `chosen_tech` before calling `research_offer.resolve`; if Nekro is meant to gain tokens on those PAX/Deepwrought research windows too, those gates need the same `research_offer.declined` treatment. Official agendas (Wormhole Research) are handled.

### Attempt 2 — compact Propaganda window, one token source, PAX gates

#### What changed

- `frontend/src/domains/technology/ReplacedResearchOverlay.tsx` — rebuilt as ONE compact floating decision window using the existing `AppModal` + `DecisionFrame` shell (`/ds` primitives, `PaymentTiles`, `ToggleChip`), no full-scene `SceneShell`, no custom replacement CSS. Footer buttons are normal-size buttons inside the box. It shows `Free` or `Cost N` once; primary second step heading is **`Gain 3 more for 6 resources`** with `Finish without it` and `Back` in the same box. First decline is **`Don't gain them`** (also in `ResearchOfferOverlay.tsx`); `Technology.tsx` second-step decline is **`Finish without it`**. Card/component subtitles no longer repeat cost/free (`Secondary · 1 strategy token`; component input label only).
- `frontend/src/domains/technology/TechnologyOverlay.module.css` — removed the old `.replaced*` custom layout rules.
- `frontend/src/domains/strategy/cards/Technology.tsx`, `frontend/src/domains/offers/ResearchOfferOverlay.tsx` — updated subtitles and decline labels; component replaced subtitle drops the duplicated cost hint.
- `frontend/src/domains/technology/ReplacedResearchOverlay.test.tsx`, `frontend/src/domains/strategy/cards/Technology.test.tsx` — assert floating shell, cost/free once, new labels and second-step heading/buttons.
- `src/core/technology.py` — removed regex/text parsing (`_GAIN_COMMAND_TOKENS`); `enabled_replacement_grant` reads the replacing ability name from the hook's `covers` and the token count only through `rules_hooks.modify(POINT_TECHNOLOGY_RESEARCH_REPLACED_TOKENS, ...)`.
- `src/core/rules_hooks.py`, `src/core/hooks/factions/nekro.py` — new MODIFY point `technology.research_replaced_tokens` registered by Nekro's `propagation_tokens_given`, which returns the same `_propagation_count` (`min(3, reinforcements)`) used by `propagation_inputs`/decision. One source for the count.
- `src/core/strategy_cards/technology.py` — `research_view` builds one shared view dict (`view`, required payment/cost keys first) and only updates the tree/skip fields when not replaced; removed the two near-duplicate returns.
- `src/core/hooks/agendas_pax.py`, `src/core/hooks/agendas_pax_5.py`, `src/core/hooks/factions/deepwrought.py` — fixed Nekro gates broken by the replaced-research payload:
  - `agendas_pax.grant_reallocation` (`agendas_pax.py:773`): now checks `research_offer.declined` (`:784`), skips chosen-tech validation when `research_replaced` (`:788`), and calls `resolve` (`:797`). Nekro answer without `tech` now gains Propagation tokens; `GRANT_OTHER` is only fired for a real researched technology (`:799`). Before this fix, the old `chosen_tech is None` early return dropped the reward entirely.
  - `agendas_pax_5._wh_research_step` (`agendas_pax_5.py:707`): uses `research_offer.declined` (`:714`) instead of requiring `chosen_tech`, so Wormhole Research resolves Nekro's replaced research and still advances the chain (`:717`). Before, a payload without a technology skipped `resolve` and lost the tokens.
  - `deepwrought.wave_research` (`deepwrought.py:836`): raises the required-research error only when `resolve` returned `None` because the player explicitly declined (`:839-845`); a replaced Nekro research now proceeds to `_next_wave` instead of 422. Before, `tech_id is None` triggered `ValueError: You must research another technology.` even for Nekro. `deepwrought.select_research` (`:1187-1204`) already guards owner gain with `not technology.research_replaced` and remains correct.
  - Added regression tests: `tests/test_pax_agendas_4.py::test_pax_research_grant_nekro_gains_tokens_instead`, `::test_pax_wormhole_research_nekro_gains_tokens`; `tests/factions/test_deepwrought.py::test_wave_function_collapse_nekro_without_named_tech`.
- Screenshots (1920×1080): `frontend/test-results/T-0905/primary-1920x1080.png`, `primary-step2-1920x1080.png`, `secondary-1920x1080.png`. 2560×1440 and 1366×768 checked by measured dialog/button boxes during the same Playwright runs (no overflow; all buttons inside the box; clear of top bar, hand dock and Decisions column). Preview servers left running: frontend `http://127.0.0.1:5313/game`, backend `127.0.0.1:8140`, primary Propagation window open on load (dismiss `A technology Guide` with `Got it` if shown; click `Gain 3 command tokens` to open the step-2 box).

#### QA outcome (Attempt 2)

- `uv run pytest -q -n auto tests/factions/test_nekro.py tests/factions/test_flows_nekro.py tests/factions/test_rulings_nekro.py tests/test_technology.py tests/test_relics.py tests/test_pax_relics_a.py tests/test_activity.py tests/test_tickets.py` — **571 passed**.
- Extra PAX/deepwrought regression run `uv run pytest -q tests/test_pax_agendas_4.py tests/factions/test_deepwrought.py` — **121 passed**.
- `uv run ruff check src tests` — **no issues** (fixed `rules_hooks.py:568` line length).
- `uv run mypy src tests` — **no issues**.
- `npx tsc --noEmit -p tsconfig.app.json` — **no errors**.
- `npx eslint src` — **no issues**.
- `npx vitest --run src/domains/technology src/domains/strategy src/domains/offers` — **317 passed**.
- Skipped: full pytest/Playwright suites (not in ticket QA; no server/account changes).

#### Anti-vacuity (Attempt 2)

- **Floating compact window** — temporarily changed `floating` to `floating={false}` in `ReplacedResearchOverlay.tsx`; `ReplacedResearchOverlay.test.tsx` failed 1/4 at `ReplacedResearchOverlay.test.tsx:34` (`expect(dialog.hasAttribute("data-floating")).toBe(true)`); restored, same tests **7 passed**.
- **Cost/free once** — temporarily changed the heading subtitle to duplicate `Cost N` / `Free research`; `ReplacedResearchOverlay.test.tsx` + `Technology.test.tsx` failed **6/7** (e.g. `Technology.test.tsx:131` `getAllByText("Cost 4 resources")`); restored, same tests **7 passed**.
- **Second-step wording** — temporarily set `paidMore = false` in `ReplacedResearchOverlay.tsx`; failed **2/7**, at `ReplacedResearchOverlay.test.tsx` heading `"Gain 3 more for 6 resources"` and `Technology.test.tsx:50` same heading lookup; restored, full domain vitest **317 passed**.
- **PAX grant gate** — temporarily reverted `if not technology.research_replaced(...)` to `if True:` in `agendas_pax.py`; `test_pax_research_grant_nekro_gains_tokens_instead` failed at `tests/test_pax_agendas_4.py:2713` (`StopIteration` from missing Propagation offer); restored, two new PAX tests **2 passed**.
- **PAX Wormhole gate** — temporarily changed `agendas_pax_5.py:714` back to `chosen_tech(params) is not None`; `test_pax_wormhole_research_nekro_gains_tokens` failed at `tests/test_pax_agendas_4.py:3274` (`assert any("Propagation" ...)`); restored, two new PAX tests **2 passed**.
- **Deepwrought wave gate** — temporarily reverted `deepwrought.py:841` to `if tech_id is None and technology.researchable_techs(...)`; both `test_wave_function_collapse_nekro_gains_tokens` and new `test_wave_function_collapse_nekro_without_named_tech` failed at `src/core/hooks/factions/deepwrought.py:841: ValueError: You must research another technology.`; restored, `-k wave_function_collapse_nekro` **2 passed**.
- **One token source / `research_view` dedupe** — pure refactors preserving view output; covered by existing `test_propagation_widok_mniej_zetonow_koszt_i_znizki` and `test_propagation_widok_badania_ma_baner` (571-pass run above).

### Attempt 3 - review rework (second-step tokens, shared replaced research, cleanup)

#### What changed

- **Second research sees the tokens left after the first** (`src/core/strategy_cards/technology.py`, `src/core/technology.py`): `research_view`/`research_options` accept `prior_researches`; the card's second-stage view simulates the token gain of the first research (and any pending propagation offers) and omits the paid second step when no tokens remain. `_on_step`/`_secondary` reject a stale paid payload with no tokens left. `technology.replaced_research_tokens(..., prior=)` and `apply_replaced_researches` are the shared token counting/applying helpers.
- **Bots** (`src/engine/legal.py`): an unpayable replaced research offer now yields the explicit decline `{"tech": None}` instead of `{}`, so mandatory and optional offers both decline through the shared rule.
- **Propagation note** (`src/core/hooks/factions/nekro.py`): when no technology is named, the note ends with "instead of researching a technology" instead of "instead of researching ".
- **Shared replaced-research handling** (`src/core/research_offer.py`, `src/core/hooks/relics_passive.py`, `src/core/hooks/agendas_directives.py`, `src/core/hooks/agendas_pax_4.py`, `src/core/hooks/agendas_pax_1.py`): Book of Latvinia, Ixthian Artifact, PAX Discretionary Spending, Hyperlane and Arms Reduction no longer ask for a technology pick for Nekro; they ask how many researches to replace, with the token total in the question, apply the same events once per research and keep the research count/cost unchanged. `research_offer.replaced_researches_input`/`researches_from_params` accept old technology payloads.
- **Declined rule dedupe** (`src/core/research_offer.py`): one flat `declined_payload`; `declined` unwraps `research`; the Technology card uses the flat helper.
- **Free-research discount naming** (`src/core/technology.py`, `src/core/research_offer.py`): `pay_zero` renamed to `consume_discount_when_free` with a docstring; existing behaviour kept (Technology card free research keeps a waiting discount, component free research consumes it) and covered by tests in `tests/test_technology.py`.
- **Frontend cleanup** (`frontend/src/domains/technology/ReplacedResearchOverlay.tsx`, `Technology.tsx`, `ResearchOfferOverlay.tsx`, tests): removed unused `playerName`/`faction` props and call sites; `TwoResearchOverlay` and `TwoReplacedOverlay` share `TwoStepOverlay`; `TechnologyOverlay`/`ReplacedResearchOverlay` accept an `initial` answer so **Back** returns to the first research with its selected technology/planets, TG, commodities and discounts restored.
- **Smaller cleanup**: parametrized deepwrought research tests and dropped optional casts in `tests/factions/test_deepwrought.py`; explained with a comment beside the `compound_planet` branch that a replaced research has no technology/colour, so normal resource payment applies; added `tests/test_player_undo.py::test_undo_of_replaced_research_restores_the_open_card`.

#### QA outcome (Attempt 3)

- `uv run pytest -q -n 4 tests/factions/test_nekro.py tests/factions/test_flows_nekro.py tests/factions/test_rulings_nekro.py tests/test_technology.py tests/test_relics.py tests/test_pax_relics_a.py tests/test_activity.py tests/test_tickets.py` - **589 passed** (`-n 4` per Attempt 3 brief).
- `uv run pytest -q -n 4 tests/test_pax_agendas_4.py tests/test_pax_agendas_0.py tests/factions/test_deepwrought.py tests/test_player_undo.py` - **241 passed**.
- `uv run pytest -q -n 4 tests/engine/test_legal_windows.py tests/engine/test_legal_choices.py` - **129 passed**.
- `uv run ruff check src tests` - **no issues**.
- `uv run mypy src tests` - **no issues**.
- `npx tsc --noEmit -p tsconfig.app.json` - **no errors**.
- `npx --no-install eslint src` (and `\.\node_modules\.bin\eslint.cmd src`) - **exit 0, no issues**; bare `npx eslint src` hits the shell's npm executable-resolution error.
- `npx vitest --run src/domains/technology src/domains/strategy src/domains/offers --maxWorkers=3` - **319 passed**.
- Skipped: Playwright/build (not requested for Attempt 3; Attempt 2 window look kept).

#### Anti-vacuity (Attempt 3)

- **Item 1 (second view)** - temporarily disabled the prior-research simulation in `research_view` (`if replaced is not None and prior_researches:` -> `if False and ...`), ran `uv run pytest -q tests/factions/test_nekro.py -k "propagation_widok_drugiego"`: **4 failed, 2 passed** at `tests/factions/test_nekro.py:253` (`assert "second" not in options`) and `:255` (`{'tokens': 3} != {'tokens': 2}` / `{'tokens': 3} != {'tokens': 1}`). Restored; green in the 589-pass run. Also temporarily made `_next_replaced_tokens` always return `3`, ran `-k "propagation_realne_zetony"`: **3 failed** at `tests/factions/test_nekro.py:275` (`assert 0 == 6`); restored; green.
- **Item 2 (legal fallback)** - temporarily reverted `{"tech": None}` to `{}` in `src/engine/legal.py`; `test_replaced_research_offer_unpayable_yields_research_decline` failed at `tests/engine/test_legal_windows.py:261` (`assert {'research': {}} == {'research': {'tech': None}}`); restored; green in the 129-pass run.
- **Item 3 (note text)** - temporarily reverted `target = tech or "a technology"` to `target = tech` in `src/core/hooks/factions/nekro.py`; `test_propagation_nota_bez_technologii_nie_ma_pustego_ogona` failed at `tests/factions/test_nekro.py:391` (`'...researching ' == '...researching a technology'`); restored; green.
- **Item 4 (shared replaced research)** - temporarily disabled the replaced branches in Book of Latvinia, Ixthian Artifact, Discretionary Spending, Hyperlane, Arms Reduction and `research_chosen` (`if False and technology.research_replaced(...)`); the five new tests failed: Book at `tests/factions/test_rulings_nekro.py:370` (`multi` != `choice`), Ixthian at `:390` (`multi` != `choice`), Spending at `tests/test_pax_agendas_4.py:1543` (`techs` still present), Hyperlane at `tests/test_pax_agendas_4.py:1745` (`KeyError: 'always'`), Arms at `tests/test_pax_agendas_0.py:2517` (`multi` != `choice`); restored; all **5 passed**.
- **Frontend Back preservation** - temporarily passed `initial={undefined}` on the first stage in `Technology.tsx`; `Technology.test.tsx` "Back keeps the first research's payment planets on the first stage" failed at `frontend/src/domains/strategy/cards/Technology.test.tsx:163` (the picked technology/Research button was not restored); restored; the test file **4 passed** and domain vitest **319 passed**.

#### Open questions

- None. Kept pre-existing behaviour for free research discounts (card keeps the waiting discount, component consumes it) and used normal resource payment for a replaced `compound_planet` research because replaced research has no technology or colour.
