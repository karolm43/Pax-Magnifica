---
id: T-0890
title: Boosts - the missing effects, a Now and Later list, and an answer to every request
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

Everything another player could do for you is in the Boosts panel: what can be asked for now, and what exists but does not work yet, with the reason. Every request ends with an answer.
When a boost fits the decision on screen, a small hint says so.

## Context

- Spec: `docs/plans/reaction-windows.md` section 7, rules `docs/rules/R54.md` 54.15. User decisions 2026-12-23; the audit found 41 official and 4 PAX registrations and no wrong one.
- API in `src/core/cooperative.py`: `register_pull:184`, `register_pull_component:206`, `_intercept_decision:348`, `available:724`, `request:876`, `decline:1077`, `expire:1095`. A PAX card that replaces an official one needs its own
  registration with `variant=`; without it `spec_for:144` answers `None` and the boost disappears without a word.
- **To add** (source text of each card from `assets/`, rulings in `docs/rules_tirules/`, `docs/rules_pax/`)

| Effect | Code (`src/core/hooks/`) | Note |
|---|---|---|
| Myru Vos, Vos Hollow | `factions/firmament.py:1083,1446` | ticked by the user 2026-11-27, never registered |
| Emissary Taivra (PAX) | `factions/ghost.py:799`, official `:714` | lost in PAX games |
| I48S (PAX) | `factions/l1z1x.py:799`, official `:661` | lost in PAX games |
| Ggrocuto Rinn (PAX) | `factions/xxcha.py:558`, official `:498` (mutual, target planet) | lost in PAX games |
| The Acropolis | `planets_legendary.py:478,513` | end of turn; check how `_register_timed` components appear in `component_for_others:420` |
| JR-XS455-O (official, PAX) | `relics_actions.py:663,715` | |
| Temporal Command Suite | `factions/nomad.py:242` | the owner of the exhausted agent asks |
| Production Biomes (official, PAX) | `factions/hacan.py:261,305` | target player |
| Sai Seravus (PAX) | `factions/ghost.py:1110` | "unless you allow it": the player who moves asks |
| Aerie Hololattice (PAX) | `factions/argent.py:327` | as above |

- **Not boosts**: action cards (a list would show a hand), Quantum Datahub Node, Aello, Jae Mir Kan, and Mathis Mathinus in PAX, whose text helps only the owner.
- **Bug to fix**: `combatants` without `mutual` for `solagent`, `letnevagent` and `nomadagentthundarian`: an owner who is one of the two fighting players never sees the other side's request, because
  `_intercept_decision:348-381` treats the effect as the owner's own. Check the card texts, reproduce it in a test, then correct the registration or the condition.
- **Answer**: accepted, declined, or no answer and nothing paid. Today `decline` and `expire` leave the requester without a word. The owner has 20 s in network (constant from T-0885, not the random close moment) and no limit in solo.
  The answer reaches the requester; the table sees what it sees today.
- **Now / Later**: only public information. "Later" says when it works or why not (exhausted agent, another phase, not a neighbour). It must not tell anything about cards in a hand.
- **Hint** in the open decision window: "<player> can help: <effect>", with "Ask". It stops nobody and only that player sees it.
- Files: `src/api/routers/boosts.py`, `frontend/src/api/useBoosts.ts`, `BottomHandDock/BoostsButton.tsx`, `offers/AbilityPrompts.tsx`; bot answers in `src/engine/{legal_social,actions_social}.py`.

## Steps

1. `docs/rules/R54.md` 54.15: the list in (e) as it really is, the additions, the 20 s, the answer.
2. The registrations and the `combatants` bug; `tests/test_cooperative_specs.py:196-212` lists the keys.
3. A guard in `tests/test_cooperative_specs.py`: an official pull whose card is replaced in PAX has a PAX registration or a line in an allow-list with the reason.
4. `src/core/cooperative.py`, `src/api/state_service.py`, the router: the answer, the later list.
5. Frontend: two parts of the panel, the answer, the hint, opening for one player (T-0889).
6. Boost tests for every row above and for Dame Briar (`bastionagent`) and Ahk Ravin (`crimsonagent`), which have none.

## Done when

- Every row of the table can be asked for in the right moment and set, does what the card says, and is not offered in the wrong one.
- In a PAX game no official boost disappears without a reason in the allow-list.
- Accepted, declined and unanswered requests each give the requester a message; an unanswered one costs nothing.
- The Later list for two states that differ only in hands is the same.
- The hint appears in a payment, a battle and a movement window, and nowhere when nothing can be asked for.

## QA

```bash
uv run pytest -q tests/test_cooperative.py tests/test_cooperative_specs.py tests/test_cooperative_turn_end.py tests/factions/test_flow_coverage.py tests/test_actor_guard.py tests/engine/test_parity_social.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/offers src/api
```

## Out of scope

- Effects of sources that are not enabled; new house rules; bots that ask for boosts.
- The look beyond the existing panel parts.
