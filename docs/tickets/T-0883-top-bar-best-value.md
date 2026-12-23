---
id: T-0883
title: Top bar - the best use of the planets is the main number, the maximum stands beside it
status: done
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

A look at the top bar tells the player what the ready planets can really pay for. The best use is the number that catches the
eye, the maximum is smaller beside it and named, and nobody has to guess what a number in brackets means.

## Context

- User decision 95 in `docs/plans/ui-refactor.md`: "best is the most important, so make it more visible, but show the max too;
  let us try to fit it into the top bar, readable". The user could not read "best 7" and "(7)" of T-0875.
- A planet is exhausted once, for resources or for influence. The numbers of `usePlanetEconomics`:
  - `optimal`: every planet pays the value it is better at. Resources and influence of this kind can be spent together.
  - `flex`: planets with two equal values. They are in neither `optimal` number and can pay for either kind.
  - `total.current...`: all ready planets pay for this one kind. This is the maximum. `total.total...` counts exhausted planets too.
- Example: Jord 4/2, Lisis 2/2, Luthien VI 3/1, Mallice 0/3, all ready: best 7 resources and 3 influence, 2 of either kind,
  maximum 9 resources or 8 influence.
- `flexSpendOnly` (Xxcha): one number for both kinds, no best.
- `GameScreen/TopBar.tsx` (`Stores`, `Stat`) and `TopBar.module.css`. Paths are under `frontend/src/domains/game-shell/components/`.
- Room is tight: the bar has container steps at 2100, 1880, 1580 and 1180 px. The axis of the bar stays on the axis of the board (decision 33).

## Steps

1. The best number is the large one, the maximum smaller and quieter beside it with a word or a mark that explains itself. No bare
   brackets. The total with exhausted planets moves to the tip.
2. The value of either kind is on the bar when it is above 0, if it can be read there at a glance; otherwise it stays in the tip.
3. The tip says in plain words what each number means. The numbers and texts for the reader (`aria-label`) say the same.
4. Best equal to the maximum: one number, no repetition. `flexSpendOnly`: one number as today.
5. Two variants as shots of the real screen for the user to choose from; the recommended one stays in the code.

## Done when

- At 1366x768 and 1920x1080 the best and the maximum are both readable without hovering and cannot be mixed up.
- Two-digit values (12 of 24) fit at every container step and at UI scale 1, 1.25 and 1.5; nothing is clipped or moves the command tokens
  off the axis.
- Trade goods and commodities keep their place and look.
- The user has chosen a variant.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/GameScreen
npx vitest --run src/domains/game-shell/components/GameScreen src/styles
```

### Anti-vacuity

- Swap best and maximum: a test in `TopBar.test.tsx` fails.
- Drop the `flexSpendOnly` branch: a test fails.

## Out of scope

- The command tokens and the units of the top bar (T-0877), the player areas, any change in the numbers themselves.

## Result

Not built. Merged into T-0877, which already reworks the top bar (queue clean-up, user decision 2026-12-23). Its numbers,
steps and acceptance points were copied there.
