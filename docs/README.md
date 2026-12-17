# Custodian Engine Documentation — Index

Start here: what the project is, which document to open, and where the code lives.

**When a document and the code disagree, the code wins.** Living documents are kept up to date;
everything in `archive/` is history and may be outdated.

## 1. Project goal

**A local engine for playing Twilight Imperium 4, ultimately with an autonomous AI bot** that plays
its own factions, so a human can play a full game against the computer.

1. **Digital board + God-Mode** — done.
2. **Referee engine** — done for the official content: phases, timing windows, combat, agendas, all
   factions and cards. Status table: [`PROGRESS.md`](PROGRESS.md).
3. **AI bot** — current stage: [`bot/PLAN.md`](bot/PLAN.md).

## 2. Living documents

| Document | Open it when |
|---|---|
| [`PROGRESS.md`](PROGRESS.md) | Session start: stage status, next steps, the newest blocks. |
| [`tickets/README.md`](tickets/README.md) | You plan or execute a block: one ticket = one block. |
| [`handoff/README.md`](handoff/README.md) | You resume work in a fresh session: the handoff brief of the last one. |
| [`ARCHITEKTURA_KODU.md`](ARCHITEKTURA_KODU.md) | You add a mechanic, a card or an endpoint: layers, hooks, "card from A to Z" (§3a), dice, errors, `web-data` contract (§4c). |
| [`RULES.md`](RULES.md) + `rules/R<NN>.md` | You touch a TI4 mechanic. `RULES.md` is the index; section N is `rules/R<NN>.md`. |
| [`rules_tirules/`](rules_tirules/INDEX.md) | You need the official rule or ruling (offline dump of tirules2.com). |
| [`briefing/`](briefing/README.md) | You write or review a faction briefing (format, source tags, writing rules). |
| [`bot/PLAN.md`](bot/PLAN.md) | You work on the bot: audit, architecture, blocks. Rules: `rules/R65.md`. |
| [`bot/ARENA.md`](bot/ARENA.md) | You write a bot algorithm, compare algorithms in the arena or play against one. |
| [`bot/FUZZER.md`](bot/FUZZER.md) | You run or extend the game fuzzer. |
| [`ANIMATIONS.md`](ANIMATIONS.md) | You add or change an animation. Contract: `rules/R64.md` §64.4–64.5. |
| [`ANIMATIONS_FEEDBACK.md`](ANIMATIONS_FEEDBACK.md) | You triage animation feedback: the user's inbox, Polish, written by the user only; the orchestrator turns each open entry into a ticket. |
| [`ANIMATIONS_UNITS_HEROES.md`](ANIMATIONS_UNITS_HEROES.md) | You work on unit or hero animations only (the scope since 2026-12-07): what is done, what waits for a redraw, what has no look. |
| [`UI_WYBOR_FRAKCJI.md`](UI_WYBOR_FRAKCJI.md) | You change the faction picker or the "Players" setup step. |
| [`UI_DECISIONS.md`](UI_DECISIONS.md) | You touch the tactical action, activation confirm, activity feed, hand dock or window layout: player-facing UI decisions. |
| [`ds/STYLE.md`](../frontend/src/ds/STYLE.md) | You touch how the game table or its windows look: the designer's visual style for pre-game and in-game UI (T-0633). |
| [`WARIANTY.md`](WARIANTY.md) | You add a fan deck, an erratum or a custom component. |
| [`LORE_STYLE.md`](LORE_STYLE.md) | You write or review card flavour in `frontend/src/entities/lore/`: the official voice and forms with printed examples, per-kind guidance, DS anti-patterns, the per-entry checklist (T-0687). |

**Generated — never edit by hand:**

| Document | Refresh with |
|---|---|
| [`POKRYCIE_HOOKOW.md`](POKRYCIE_HOOKOW.md) + `pokrycie_hookow/` (details) | `uv run python -m src.audit.hook_coverage --write` |
| [`OKNA_CZASOWE.md`](OKNA_CZASOWE.md) (timing windows of every component) | `uv run python -m src.audit.timing_catalog --write` |
| [`AUDIT_OFFER_INPUTS.md`](AUDIT_OFFER_INPUTS.md) (decision forms; the verdicts are manual) | `uv run python scripts/audit_offer_inputs.py` |

**Grep only, never read in full:** `OKNA_CZASOWE.md`, `rules/R62.md` (one subsection per faction),
`rules_tirules/tirules.json`, `archive/PROGRESS_ARCHIWUM.md`.

**Local data, not in git:** `data.local/asyncti4/statistics.json` (234 MB) is an AsyncTI4 export of
27,524 games, the data source of the strong bot and PAX balance plans. Its structure is described in
[`plans/bot-ti4-plan.md`](plans/bot-ti4-plan.md) section 4. Never open it whole; a fresh clone does
not have it.

## 3. Plans — agreed or proposed, not started

| Document | Content |
|---|---|
| [`plans/pax-dodatek-plan.md`](plans/pax-dodatek-plan.md) | Plan 1: the PAX expansion (Absol + Black Spectrum). |
| [`plans/pax-karty.md`](plans/pax-karty.md) | Full card texts and the user's choices for plan 1. |
| [`plans/bot-ti4-plan.md`](plans/bot-ti4-plan.md) | Plan 2: the strong bot, data sources, learning. Current bot work: `bot/PLAN.md`. |
| [`plans/pax-balans-plan.md`](plans/pax-balans-plan.md) | Plan 3: balancing PAX. |
| [`plans/PLAN_KONTA_LOBBY.md`](plans/PLAN_KONTA_LOBBY.md) | Accounts, game history, drafts (Supabase). |

## 4. Archive — finished, kept for the record

| Document in `archive/` | What it records |
|---|---|
| `PROGRESS_ARCHIWUM.md` | Every finished block from Phase 1 to 2026-12-01. |
| `PLAN_PELNA_ROZGRYWKA.md` | Main engine plan (E1–E8, phases C/H/N), central-point audit, hook point catalog. |
| `PLAN_FRAKCJE.md` | Faction plan and the definition of done of a faction block (§2). |
| `PROJEKT_KARTY_STRATEGII.md` | Design of strategy cards 1–8 and the choice of the `te` set. |
| `PLAN_OKNA_DECYZJI.md`, `PLAN_TACTICAL_ACTION_WINDOW.md` | Decision windows (U1–U6) and the tactical action window. |
| `ASSUMPTIONS_DO_DECYZJI.md`, `ASSUMPTIONS_OTWARTE.md`, `ASSUMPTIONS_SPRZECZNOSCI.md` | User decisions on rule assumptions (2026-11-28 to 11-30); the result is in `rules/`. |
| `faction_components_checklist.md` | The user's choice of sellable / pull components (`rules/R54.md` 54.15 e). |
| `REVIEW_2026-12-01_CODE_AUDIT.md`, `REVIEW_2026-12-01_AUDIT_FIXES.md` | Code audit and what was fixed. |
| `ANIMATIONS_PLAN_2026-12-01.md` | Original per-faction animation plan with every idea. |
| `ARCHITEKTURA_PO_MIGRACJI.md`, `PORT_ASYNCTI4_PLAN.md`, `plan_faza1_interaktywna_mapa.md` | Migration to the `ti4_web` frontend and Phase 1. |
| `specyfikacja_techniczna_i_architektura_systemu.md` | Original vision and the four bot layers (§4). |

**Housekeeping:** a finished plan moves to `archive/` in the same block that finishes it, together
with the references to it. When `PROGRESS.md` passes 40 KB, its oldest blocks move to
`archive/PROGRESS_ARCHIWUM.md`.

## 5. Repository map

```
src/core/       rules referee: pure state -> state, no HTTP; hooks/ = asymmetry by topic
src/api/        thin routers, web_data (UI contract), seats, saves, state_service (the only commit)
src/engine/     AI bot: same core/ functions, never imports api/
src/audit/      data auditor (uv run python -m src.audit) and report generators
frontend/src/   React viewer: domains/ (features), ds/ (design system), entities/ (bundled data)
frontend/e2e/   Playwright scenarios
tests/          one file per module; factions/ (rulings, API flows), rulings_general/, engine/ (slow)
assets/         game data (JSON in git, graphics and fonts outside)
audit/          auditor config: image manifest, count baseline, allowlists
data.local/     big local data sets (outside git), see section 2
scripts/        tools (E2E server, tirules scraper, offer-input audit)
TI4_map_generator_bot/   AsyncTI4 source (Java, outside git) - read-only reference, never link
```

Commands, QA and commit rules are in `AGENTS.md`; installation for players is in the root `README.md`.
