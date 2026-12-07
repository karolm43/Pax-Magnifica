---
id: T-0211
title: PAX agenda history Emergency Session row and Imperial blocked Mecatol point (logic + plain UI)
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

In a PAX game the agenda history shows an Emergency Session as its own readable row instead of a blank line, and
the Imperial strategy window tells the truth when a law blocks the Mecatol Rex victory point: it does not promise
"+1 victory point", and it says a secret objective is drawn instead when the engine will draw one.

## Context

- Phase 5 of the PAX plan (`docs/handoff/ACTIVE.md`). Logic and a plain working UI only; the look comes in a
  later designer ticket.
- Backend already exposes the data, no backend change needed:
  - Emergency Session history entry `{"number", "agenda", "emergency": true}` written at
    `src/core/agenda_phase.py:213-215`, serialized raw at `src/api/web_agenda.py:273`.
  - Imperial: `src/core/strategy_cards/imperial.py:129` (`blocked`), `:133` (`will_draw`), `:141`
    (`mecatolVPBlocked`); T-0197 keeps the secret-objective draw when the point is blocked.
- Frontend today: `AgendaHistoryEntry` type (`frontend/src/entities/data/types.ts:910-926`) has no `emergency`;
  `frontend/src/domains/agenda/AgendaHistory.tsx:52-78` renders it as an ordinary row with an empty outcome.
  `frontend/src/domains/strategy/cards/Imperial.tsx:80` reads only `o.mecatol`; `:107-115` hardcodes
  "you gain 1 victory point".
- Rules: `docs/rules_pax/C_agendas.md` (Emergency Session, the Mecatol point laws), `docs/rules/R51.md`.
- Tests query by ARIA roles (`getByRole`). Player-facing text in plain English, no jargon.

## Steps

1. `frontend/src/entities/data/types.ts` — `emergency?: boolean` on `AgendaHistoryEntry`; Imperial option fields
   `mecatolVPBlocked?: boolean`, `will_draw?: boolean` (match the exact backend keys).
2. `frontend/src/domains/agenda/AgendaHistory.tsx` — an Emergency Session entry renders as its own row: the card
   name and a short "Emergency Session" label, no empty outcome cell.
3. `frontend/src/domains/strategy/cards/Imperial.tsx` — when `mecatolVPBlocked`, do not show "+1 victory point";
   show why (blocked by a law in play) and, when `will_draw`, that a secret objective is drawn.
4. Vitest: `+frontend/src/domains/agenda/AgendaHistory.emergency.test.tsx` and
   `+frontend/src/domains/strategy/cards/Imperial.blocked.test.tsx` cover both states and the unchanged base case.

## Done when

- An Emergency Session entry is a readable row in the agenda history.
- The Imperial window never promises a blocked point and shows the secret-objective draw.
- Tests: the two new vitest files pass; the official (non-blocked) Imperial text is unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda src/domains/strategy/cards
npx vitest --run src/domains/agenda src/domains/strategy
```

## Out of scope

- Any `src/**` backend file; animation or styling beyond the existing components (designer ticket later).
- Other agenda windows.

## Result

### Changed files

- `frontend/src/entities/data/types.ts` — `emergency?: boolean` on `AgendaHistoryEntry`; new
  `ImperialOptions` type with `mecatolVPBlocked?: boolean` and `will_draw?: boolean` (backend keys).
- `frontend/src/domains/agenda/AgendaHistory.tsx:55-71` — an `emergency` history entry renders the card
  name plus "Grants one extra agenda this phase." instead of falling through to an outcome cell.
- `frontend/src/domains/strategy/cards/Imperial.tsx:82-132` — Imperial primary reads `mecatolVPBlocked`
  and `will_draw`; the blocked state says a law in play blocks the Mecatol Rex point and (when
  `will_draw`) that a secret objective is drawn. `over_limit` now gates the return picker on the draw
  actually happening, so a blocked point still lets an over-limit player return a card.
- `frontend/src/domains/agenda/AgendaHistory.emergency.test.tsx` (new).
- `frontend/src/domains/strategy/cards/Imperial.blocked.test.tsx` (new).

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — `TypeScript: No errors found`.
- `npx eslint src/domains/agenda src/domains/strategy/cards` — `ESLint: No issues found`.
- `npx vitest --run src/domains/agenda src/domains/strategy` — `PASS (79) FAIL (0)`.

### Anti-vacuity

- Agenda: temporarily removed the `h.emergency` branch from `AgendaHistory.tsx`; the new test failed at
  `AgendaHistory.emergency.test.tsx:29` (`getByText("Grants one extra agenda this phase.")`), and the
  dumped DOM showed the bug itself — the empty outcome rendered as a bogus "Against" cell. Restored the
  branch; `PASS (5) FAIL (0)` for both new files.
- Imperial: temporarily restored the old `mecatol ? "gain 1 victory point" : ...` hint; the new test
  failed at `Imperial.blocked.test.tsx:44` (`expected <b>gain 1 victory point</b> to be null`) while the
  other two cases stayed green. Restored the blocked branch; both new files green again.

### UI for the designer

- Agenda history, "Resolved this phase" block: `frontend/src/domains/agenda/AgendaHistory.tsx:55-57`.
  Current look: a normal history row — bold card name "Emergency Session" and the plain sentence
  "Grants one extra agenda this phase."; no outcome cell, no icon, no special styling.
- Imperial primary hint: `frontend/src/domains/strategy/cards/Imperial.tsx:113-131`. Current look: the
  shared `Hint` paragraph. Blocked state reads "you control Mecatol Rex, but a law in play blocks the
  **Mecatol Rex victory point**. Instead, you **draw 1 secret objective**." — no warning icon or colour;
  the normal states keep the old sentence.

### Skipped checks / open questions

- None skipped. No backend changes; no backend QA run.
- Note: the old fallback labelled an empty outcome "Against" (it is exactly the blank-line bug the ticket
  describes); the emergency branch now bypasses it. No open questions.
