---
id: T-0905
title: Nekro takes its 3 command tokens in a plain window, not in the technology tree
status: open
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
