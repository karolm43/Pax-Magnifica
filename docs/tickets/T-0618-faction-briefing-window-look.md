---
id: T-0618
title: Faction briefing window look - a commander's dossier for your faction
status: open
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

The briefing a player gets at game start reads like a personal mission dossier: faction portrait and crest, the
one-line identity, then How you play / Your edge / Rules to remember / Watch out set apart and easy to scan, with the
faction's components below. It is readable in under two minutes and fits in one window without covering the top bar.

## Context

- Logic and DOM contract: T-0617 (`frontend/src/domains/briefing/FactionBriefing.tsx`, roles and tests stay).
- Same family as the intro spotlight (T-0614: dossier card, portrait chain `FactionBackdrop.tsx`
  `portraitCandidates`, `useFactionAccent`) and the faction preview (`frontend/src/domains/setup/preview/`).
  `FactionSummary` keeps its own look - frame it, do not restyle it.
- Window rules (AGENTS.md, user decision 2026-12-09): no window covers the top bar (`--map-viewport-top`); stacking
  only from `frontend/src/styles/zIndexVariables.css`; DS `frontend/src/ds/`; 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`).
- "Rules to remember" source labels must be visible but quiet (small caps / muted), so the rule text leads.
- Shots: open a new game with Creuss, Hacan, Nekro (T-0616 content) and shoot the window at 1280/1366/1920 plus one
  with the briefing reopened from the faction sheet; save under `fuzz_reports/briefing/`.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `frontend/src/domains/briefing/FactionBriefing.module.css` - layout, header with portrait/crest/accent, section
   styles, scroll region for long content, entrance motion (reduced motion: none).
2. `frontend/src/domains/briefing/FactionBriefing.tsx` - presentation markup only.
3. Shots listed in `## Result`.

## Done when

- The window reads as a dossier, fits at 1280 without covering the top bar, the four sections are distinct, and
  T-0617 tests stay green.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/briefing
npx vitest --run src/domains/briefing src/styles
```

## Out of scope

- Behaviour (T-0617), content, `FactionSummary` internals, intro (T-0614).
