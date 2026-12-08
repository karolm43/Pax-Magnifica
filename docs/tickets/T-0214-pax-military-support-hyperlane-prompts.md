---
id: T-0214
title: PAX Military Support in the strategy window and Hyperlane passage consent with context (logic + plain UI)
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

Two PAX decisions that today pop up as bare generic offers get the context a player needs. When a player holds
Military Support and a strategy card's secondary window is open, the strategy window says the note can be played
here and lets them play it from there. When the Hyperlane Development Program law asks a player to consent to a
foreign ship passing through their hyperlane systems, the prompt names who asks and which systems it concerns, and
the map highlights those systems while the prompt is open.

## Context

- Phase 5 of the PAX plan (`docs/handoff/ACTIVE.md`). Logic and a plain working UI; the look comes later.
- Backend already exposes both; no backend change:
  - Military Support: condition `src/core/hooks/promissory_pax.py:576-588`, secondary-window provider `:612-630`,
    planet choice `:599-609`, effect `:633-651`. Today only the generic hand-reaction path shows it
    (`frontend/src/domains/offers/HandReactionPrompts.tsx:43`, `TurnControls/ActionCardPlayModal.tsx:63`);
    `frontend/src/domains/strategy/cards/*` never references it.
  - Hyperlane: PERMIT `src/core/hooks/agendas_pax_4.py:1071-1098`; consent offer `hyperlane_allow_pass` (optional)
    `:1105-1118`, fired for every player `:1121-1133`; standing key `agendas:absol_hyperlane:pass` `:1101`. Today a
    generic optional offer in `frontend/src/domains/offers/AbilityPrompts.tsx:87`.
- Rules: `docs/rules_pax/C_promissory_notes.md` (Military Support), `docs/rules_pax/C_agendas.md` (Hyperlane
  Development Program). Planets/systems are picked only on the map (AGENTS.md); Military Support's planet choice
  must use the existing map pick, not a list.
- If the offer payload lacks what the prompt must show (asker, systems), stop and set `blocked` with the exact
  backend field needed; do not edit `src/**`.

## Steps

1. Strategy window: when the player has a playable Military Support during a secondary window, show a line and a
   button that opens the existing note play flow (reuse the hand-reaction / `PromissoryNote` path).
2. Hyperlane consent prompt: name the asking player and the systems; highlight those systems on the map while the
   prompt is open (reuse an existing map highlight mechanism).
3. Tests: `+frontend/src/domains/strategy/cards/MilitarySupport.prompt.test.tsx` and
   `+frontend/src/domains/offers/HyperlaneConsent.test.tsx`.

## Done when

- A Military Support holder sees and can play the note from the strategy window.
- The Hyperlane consent prompt names the asker and the systems, and the map shows them.
- Tests: both new vitest files pass; generic offers unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy src/domains/offers
npx vitest --run src/domains/strategy src/domains/offers
```

## Out of scope

- Any `src/**` backend file; `frontend/src/domains/map/components/layers/**` and `KeyMoments/**` (designer T-0213
  runs in parallel); the production window (T-0215).

## Decision (orchestrator, 2026-12-08)

Option 2 (standing consent, the ruling in `docs/rules_pax/C_agendas.md` Hyperlane Development Program reads it as a standing permission per player). Step 2 moves to a follow-up ticket that adds `OfferView.source` and `systems` (backend, lane A files) once lane A is free; this ticket closes with step 1. The builder's analysis follows.


Step 2 (the Hyperlane consent prompt) is blocked: the offer payload carries neither the asking
player nor the systems. Verified by running the PAX law outcome (`hyperlane_for_permissions`) and
reading `offer_view`: the consent offer is created once per player when the law resolves, with
`ctx = {ability: "agendas:hyperlane:pass", player: <decider>, subject: <decider>}`, and
`GET /offers` returns only `id`, `player_id`/`owner_id` (= the decider), the label
"Hyperlane: allow other ships through yours", empty `text`/`kind`/`source`/`inputs`, `deal: null`.
No player is moving at that moment, so there is no asker and no route to name.

Which flow should be built (the prompt wording and flow are your design decision)?

1. **Per-passage consent.** Raise the offer in the movement step
   (`movement.pass_foreign_ships`, `src/core/movement_paths.py`) for the system's ship owner with
   `ctx = {"mover": <player id>, "systems": [<position>, ...]}`, and expose `asker` and `systems`
   (or the raw offer `ctx`) on `OfferView` (`src/api/routers/offers.py`). The prompt then names the
   moving player and the systems it concerns.
2. **Standing consent at law resolution (today).** Expose `OfferView.source =
   "agendas:hyperlane:pass"` (the `@on_event` consent hook registers no `covers=`, so `source` is
   empty and the UI can only match the English label) plus `OfferView.systems: list[str]` (the
   decider's ships in empty non-anomaly systems). The prompt names the law, not a player.

Step 1 (Military Support) is implemented and green either way.

## Result

### Changed files

- `frontend/src/domains/strategy/cards/MilitarySupport.tsx` (new) — the row: one per human hand at
  the screen holding a playable Military Support (`humanHandOwners` + `usePromissoryPlayability`,
  template `ms`), with a `Play <name>` button that opens the existing note flow
  (`ActionCardPlayModal kind="note"`, planet picked on the map).
- `frontend/src/domains/strategy/PromptParts.tsx` — `PromptShell` renders the row under the card
  header when `badge === "Secondary"` (the strategy window during a secondary follow).
- `frontend/src/domains/strategy/cards/MilitarySupport.prompt.test.tsx` (new) — three cases:
  playable in a secondary window (button opens the note form for the right holder/note), not
  playable → no row, primary window → no row.
- Step 2 (Hyperlane) not implemented — see `## Question`. `HyperlaneConsent.test.tsx` not created.

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — `TypeScript: No errors found`.
- `npx eslint src/domains/strategy src/domains/offers` — `ESLint: No issues found`.
- `npx vitest --run src/domains/strategy src/domains/offers` — `PASS (79) FAIL (0)` (the three new
  cases included; the other suites in both folders unchanged).
- `uv run pytest -q tests/test_tickets.py` — `Pytest: 6 passed`.

### Anti-vacuity

- `MilitarySupport.prompt.test.tsx > offers the note in a secondary window and opens the note play
  flow`: commented out the `{badge === "Secondary" ? <MilitarySupportPrompt /> : null}` line in
  `PromptParts.tsx` → the test failed with `Unable to find an accessible element with the role
  "button" and name "Play Military Support"` (`MilitarySupport.prompt.test.tsx:95`), while the two
  negative cases stayed green. Restored the line → `PASS (3) FAIL (0)`.

### UI for the designer

- Row location: `frontend/src/domains/strategy/PromptParts.tsx` (directly under the card header,
  secondary windows only). Current look: the shared `.row` from `StrategyPrompt.module.css` — a
  14 px player tag, the plain sentence “**<player>** can play **Military Support** here”, a dimmed
  second line “Place the infantry on a planet you control - pick the planet on the map.”, and a
  small `Play Military Support` button (`IconCards`).
- The button opens the standard note form (`ActionCardPlayModal`) as a floating window over the
  strategy window; the planet is chosen on the map. The row disappears as soon as the note is
  played or the reaction window closes.
- No colour, icon motion or transition beyond the existing components. The Hyperlane half has no
  UI yet (blocked).

### Skipped checks / open questions

- Step 2 blocked: the Hyperlane consent offer carries no asker and no systems (see `## Question`);
  no `HyperlaneConsent.test.tsx`, no map highlight.
- Network mode: only the addressed player sees the strategy window (`canActAs`), so in a LAN game
  the holder still reaches the note through the existing “Window open now” hand-reaction row; the
  new in-window row shows when the holder is at the screen (local/host view).
- A PAX game also opens the note's window during the primary ability; the row is limited to
  secondary windows per the ticket (the primary strategy window would need the same line).

