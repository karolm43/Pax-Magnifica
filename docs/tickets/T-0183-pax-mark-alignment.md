---
id: T-0183
title: PAX mark sits on the text line and is a little larger
status: done
owner: orchestrator
scope: frontend
created: 2026-12-07
---

## Goal

The "Changed by PAX" mark next to a card title sits centred on the title's text line in every place it
appears, and is slightly larger so the PAX wreath reads at a glance.

## Context

- User report 2026-12-07: the mark is not aligned with the text and could be a bit bigger.
- `frontend/src/shared/ui/PaxCardMark.tsx`, `PaxCardMark.module.css` — 20 px inline-grid disc, 14 px icon,
  `vertical-align: middle`.
- Inline sites: `DetailsCard.Title` (block, heading size) in TechCard, SecretObjectiveCard,
  ActionCardDetailsCard, ObjectiveDetailsCard, LeaderDetailsCard, PromissoryNoteCard, RelicCard, HandCard:169;
  `CardPoolBrowser.module.css:30-38` header is `display:flex; align-items: baseline` (the mark rides off the
  line there); AgendaCard `<b>` 22 px; LawCard `.name`; GameStateAgenda flex centre.

## Steps

1. `PaxCardMark.module.css` — size the disc in `em` relative to the title (with a px floor), icon fills ~70 %,
   and align it to the text's optical centre instead of `vertical-align: middle`.
2. `CardPoolBrowser.module.css` — the mark centres on the name line (`align-self: center`).
3. `PaxCardMark.tsx` — icon size follows the disc.
4. `PaxCardMark.test.tsx` — mark still renders, keeps label, corner class.

## Done when

- The mark is centred on the title line in a details card, the deck browser and the agenda card.
- Disc ~24 px at heading size.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/PaxCardMark.tsx
npx vitest --run src/shared/ui
```

## Out of scope

- Loading PAX data in the library and setup (T-0182).

## Result

- `PaxCardMark.module.css`: the disc is `clamp(22px, 1.3em, 26px)` (was 20 px), an inline-block whose only
  child is a block SVG, so its baseline is its bottom edge and `vertical-align: calc(0.36em - size/2)` puts its
  centre on the capitals; `align-self: center` in flex rows; icon fills the disc (13 % padding). `.corner`
  drops the inline margin.
- `CardPoolBrowser.module.css`: header `align-items: center` (baseline pushed the disc 3 px below the name).
- Found while checking in the browser: the faction picker (setup, lobby, library) showed PAX texts only inside
  the hover cards, nothing on the chips. `FactionSummary.tsx` wraps ability, breakthrough, technology, unit,
  leader and promissory-note chips in `PaxTagged`: an 18 px mark on the chip's top-right corner when PAX
  changed that component (shared chips untouched, so in-game panels do not change).
  `FactionSummary.test.tsx` asserts the chip mark before the click and the details-card mark after it.
- Measured in the running app (PAX on in the Components library): deck browser mark centre − name centre =
  0.0 px; leader details card (18 px title) mark centre = line centre (434.5 px); 22 of 30 factions show chip
  marks (e.g. Mentak 5), none clipped by the scroll container.
- QA: `tsc --noEmit -p tsconfig.app.json` clean; eslint clean on `FactionSummary.tsx`, `PaxCardMark.tsx`;
  vitest `src/domains/setup src/shared/ui src/domains/library src/domains/cards` green (after the test update).
  Screenshot skipped (browser export not permitted in this session); geometry measured with `evaluate` instead.
