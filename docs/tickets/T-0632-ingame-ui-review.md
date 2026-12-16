---
id: T-0632
title: In-game UI review - findings per surface for the game table outside the decision windows (top bar, player boards, tech, objectives, strategy cards, map chrome)
status: done
owner: orchestrator
scope: docs
created: 2026-12-16
---

## Goal

One review document lists everything that looks bad, cramped or inconsistent on the game table itself - the parts a
player stares at all game that no earlier review covered: the top bar and resource bar, the faction / player boards,
the technology overlay, objectives on the table, the strategy-card table and unpicked cards, the secret hand, the map
toolbar and map chrome, notifications and phase notices, key moments, and the in-game modals (shortcuts, settings,
search, chronicle). The user's words (2026-12-16): fix the ugly UI elements, review the UI. Each finding names the fix
and an owner ticket, so the designer (GPT-6.3 Astra) gets exact, judged work.

## Context

- User request 2026-12-16; the review runs on Claude (orchestrator, Opus) because judging shots is the step cheaper
  models miss (`docs/handoff/ACTIVE.md`: "Opus shot check is the real visual gate"). A worker may pre-read sheets
  when DeepSeek is back; Opus writes every verdict. The verdict is "this is a problem", not "do it this way".
- Already reviewed - do NOT re-review, only cross-reference: decision windows and scenes
  `docs/audit/2026-12-14/SHELL_REVIEW.md` (`## Scenes and decision windows`, owned by T-0566..T-0572, T-0582,
  T-0586, T-0587, T-0590), pre-game screens `docs/audit/2026-12-15/PREGAME_REVIEW.md` (T-0607..T-0609). A problem
  that one of those open tickets already owns is listed once as "covered by T-xxxx", not as a new finding.
  Also already owned (user reports 2026-12-16): top bar clutter and the step trail -> T-0635; turn panel shrinking
  off-turn -> T-0634; bottom HUD overlaps (hand dock, follow prompt, own strategy card, turn panel) -> T-0636.
- Surfaces to cover (components under `frontend/src/domains/game-shell/components/`): `ResourceBar`, `chrome`,
  `navigation`, `TabsControls`, `FactionsInGame`, `StrategyCardTable`, `UnpickedSCs`, `SecretHand`, `CardPool`,
  `FloatingMapToolbar`, `Notifications`, `PhaseNoticePanel`, `KeyMoments`, `GameEventPanel`, `GeneralTechCatalog`,
  `KeyboardShortcutsModal`, `TurnControls` (panel look only; T-0337/T-0347 content is decided); plus
  `frontend/src/domains/technology/TechnologyOverlay.tsx`, `frontend/src/domains/objectives/**`,
  `frontend/src/domains/player/**` (player board, planet cards), `frontend/src/domains/map/**` (tile labels,
  unit stacks, tokens, selection glow), `frontend/src/domains/chat/**`, `frontend/src/domains/search/**`,
  `frontend/src/domains/chronicle/**`, `frontend/src/domains/settings/**` (in-game entry).
- Shots: the agent playtest harness (T-0344) `npm run e2e:playtest` (own backend :8100, frontend :5273; env
  `PLAYTEST_GAMES`, `PLAYTEST_MINUTES`) photographs bot games at 1920x1080 with every 10th shot at 1366x768 into
  `fuzz_reports/playtest/<game>/`. Bots never open overlays, so the overlays are shot separately (step 2).
  `fuzz_reports/` is git-ignored. The old 2026-12-13 playtest shots are stale - clear `fuzz_reports/playtest/` first
  (keep a dated copy).
- Port rule: the shot runs (steps 1-2) use :8100/:5273 like the designer's own shots - run them BEFORE the designer
  lane starts T-0607 or between two designer tickets, never during one. Reading and writing (step 3) can overlap.
- Criteria: `docs/UI_DECISIONS.md` (e) window layout and (f) balanced layout, no jumping; AGENTS.md frontend
  conventions (12 px floor, top bar never covered, z-index only from `zIndexVariables.css`, same game object = same
  component everywhere); design system `frontend/src/ds/` (`tokens.css`, `index.ts`).

## Steps

1. Game-table shots: move `fuzz_reports/playtest/` to `fuzz_reports/playtest_2026-12-13/`, then in `frontend/` run
   `PLAYTEST_GAMES=official-4p,pax-3p PLAYTEST_MINUTES=25 npm run e2e:playtest`. Pick from the result one
   representative shot per phase (strategy, action, status, agenda if reached) per game, at 1920 and 1366.
2. Overlay shots: load a mid-game state on the :8100 backend (a playtest game or `saves/`) and shoot each surface of
   the Context list that the bots did not show (technology overlay, opened player board, objectives, secret hand,
   card pool, shortcuts modal, in-game settings, search, chronicle, chat) at 1920x1080 and 1366x768. Use a throwaway
   Playwright script or the in-app browser; save into `+fuzz_reports/ingame_review/` (git-ignored) - no script is
   committed and no repo file outside `docs/` is changed.
3. Write `+docs/audit/2026-12-16/INGAME_REVIEW.md`:
   - `## Run facts` - shot sources, counts, widths, commit hash.
   - `## Findings` - one row per problem: id `IG-<nn>`, surface, width, what is wrong (what the eye sees, with the
     shot path), which hard constraint it breaks if any, likely file(s), and the owner: an existing open ticket
     ("covered by T-xxxx") or `NEW` (the director tickets those). Describe the PROBLEM, never the visual solution:
     the designer has full authority over the look (user decision 2026-12-16).
   - `## Patterns` - problems seen on 3+ surfaces (same as `SHELL_REVIEW.md` `## Patterns for the director`); these
     are the input of T-0633 (the designer's own style spec).
   - Every surface of the Context list has either findings or an explicit "no finding" line.
4. `docs/tickets/QUEUE.md` notes: one line under the block 87 notes with the count of findings (`NEW` vs covered).

## Done when

- `INGAME_REVIEW.md` exists with run facts, findings for every listed surface (or "no finding"), and patterns.
- Every finding has a shot path, a fix and an owner (existing ticket or `NEW`).
- No file outside `docs/audit/2026-12-16/`, `docs/tickets/` and git-ignored `fuzz_reports/` changed.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Code changes of any kind; new e2e specs in the repo.
- Decision windows and scenes (SHELL_REVIEW), pre-game screens (PREGAME_REVIEW), the 3D dice stage, trailer.
- Writing the style spec (T-0633) or new fix tickets (director).

## Result

- `docs/audit/2026-12-16/INGAME_REVIEW.md`: run facts, 22 findings (17 game-table from 529 playtest shots, 5 overlays from 20 shots), patterns for T-0633.
- 13 `NEW` (IG-01, 02, 03, 10, 11, 12, 13, 15, 18, 19, 20, 21, 22) for the director to ticket; 9 covered by open tickets (T-0568, T-0570, T-0572, T-0586, T-0590, T-0634, T-0635, T-0636).
- Shots: `fuzz_reports/playtest/{official-4p,pax-3p}/`, `fuzz_reports/ingame_review/` (git-ignored). Verdicts by Opus (orchestrator); overlay shots taken by a builder on isolated ports :8200/:5473.
- Incident: the overlay worker briefly killed the designer's :8100 e2e backend during T-0608's shell audit; T-0608 re-runs its audit on clean ports.
