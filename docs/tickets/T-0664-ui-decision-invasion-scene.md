---
id: T-0664
title: UI decisions record the fullscreen invasion scene and the framed battle
status: done
owner: scribe
scope: docs
created: 2026-12-16
---

## Goal

Agents read the current user decisions: the invasion is a fullscreen scene again (planets scene, then the ground
battle scene, two windows one after the other with a smooth transition); the action panel keeps movement, space
cannon and production; the battle stays under the top bar with its own frame and keeps the hand dock visible.

## Context

- User decisions 2026-12-16 (director session): "chcę tak jak było wcześniej, ale nie 1 do 1, tylko porządnie:
  najpierw scena z tymi planetami itd., potem nowa scena tej bitwy naziemnej - to są 2 okna, ale raz po sobie,
  przejście płynne"; battle "pod paskiem, ale z własną ramką"; hand dock must be visible in battle.
- `docs/UI_DECISIONS.md:7-17` (a) currently says the action panel hosts the invasion (T-0640) - superseded for the
  invasion only. (g) fluid flow and the click budget stay.
- Follow-up tickets: T-0662, T-0663, T-0665, T-0666.

## Steps

1. `docs/UI_DECISIONS.md` - rewrite (a): the action panel hosts movement, space cannon and production; the invasion
   (bombardment, landing, Space Cannon Defense, establish control) opens a fullscreen invasion scene; ground combat
   is a second fullscreen scene (battle) that follows it with a smooth transition and returns to it; space combat
   is the battle scene too. Reference T-0665, T-0671, user decision 2026-12-16 (supersedes T-0640 for the
   invasion). Add the user decisions 2026-12-17: Space Cannon Offense stays in the action panel; the landing
   target is picked on the planet cards inside the scene; while a scene is open the action panel is hidden
   completely and returns in its fixed place afterwards.
2. `docs/UI_DECISIONS.md` - add to (e) or a new short item: fullscreen scenes sit under the top bar with their own
   framed header and keep the hand dock visible (T-0662, T-0671, user decision 2026-12-16).

## Done when

- (a) and the new item state the decisions with their date and tickets; no other section changed.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Code, `docs/rules/**`, other tickets.

## Result

- `docs/UI_DECISIONS.md` (a) rewritten: the action panel hosts movement, Space Cannon Offense and production; the
  invasion is a fullscreen scene on the system's planets (landing target on the planet cards); ground combat is the
  battle scene that follows and returns; space combat is the battle scene; the panel is hidden while a scene is open
  and returns in its fixed place. T-0640's "action panel hosts the invasion" marked superseded for the invasion.
- New `docs/UI_DECISIONS.md` (h): scenes under the top bar with a framed header, hand dock visible.
- Not recorded here on purpose: the coexist choice once per planet per invasion is a rules decision, recorded by
  T-0660 in `docs/rules/R40.md` (in progress), not a UI decision.
- Sections (b), (c), (e)-(g) unchanged; (d) was touched for consistency (a second carve-out for the invasion
  scene's planet cards). QA: `uv run pytest -q tests/test_tickets.py`.

### Attempt 2

- Added the (d) carve-out so the invasion scene's planet cards are named as the second exception to
  "planets/systems are selected only by clicking the map"; the ticket Result now notes (d) was touched.
- Corrected the Result: the coexist-once decision is recorded by T-0660 in `docs/rules/R40.md` (in progress), not
  already present; dropped "once-per-invasion coexist choice" from the ticket title.
- QA: `uv run pytest -q tests/test_tickets.py`.
