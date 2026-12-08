---
id: T-0220
title: Hyperlane Development Program consent prompt and its map highlight - finished look
status: done
owner: designer
scope: frontend
created: 2026-12-08
---

## Goal

The Hyperlane Development Program consent prompt reads as a law asking a standing permission: the law's name and
seal, the systems it concerns as readable chips, and a calm map highlight of those systems while the prompt is open.
A player answers it without guessing what they allow.

## Context

- Logic ticket (committed): `docs/tickets/T-0216-pax-hyperlane-consent-context.md` - its `### UI for the designer`
  section lists `frontend/src/domains/offers/HyperlaneConsent.tsx` + `.module.css`, the `OffersModal.tsx` hook-in
  and the highlight it reuses.
- Ruling: `docs/rules_pax/C_agendas.md` `## Hyperlane Development Program` (standing permission per player; the
  route opens only when every other player with ships there allows it) - the prompt text may say this in one plain
  line.
- Look references finished tonight: Military Support row (`frontend/src/domains/strategy/cards/MilitarySupport.tsx`),
  PAX holdings (`frontend/src/domains/player/components/PlayerCardShared/PaxHoldings.tsx`). The PAX seal is the only
  PAX marker. Tone `docs/ANIMATIONS.md:22-35`: the map highlight is static or a single slow settle, no pulse.
- Tests query by ARIA roles; keep the labels the T-0216 tests use.

## Steps

1. `HyperlaneConsent.tsx` / `.module.css` - law title with seal, one plain line of what is allowed, the systems as
   chips with the system name, Allow / Decline aligned with the decision window's buttons.
2. Map highlight - readable over any tile, calm, removed when the prompt closes.
3. Tests: keep `HyperlaneConsent.test.tsx` green; add `+frontend/src/domains/offers/HyperlaneConsent.look.test.tsx`
   for new structure.
4. Stills to `frontend/test-results/T-0220/` (free ports only, never :5173/:8000; stop servers after).

## Done when

- The prompt and its highlight read at a glance; stills show both.
- Tests: offers vitest passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers
npx vitest --run src/domains/offers
```

## Out of scope

- Any `src/**` backend file; other offers; per-passage consent.

## Progress

- Done: component + CSS, OffersModal seal, `still` map highlight, look tests, QA green, stills captured,
  servers stopped. Next: none (review).

## Result

Files:
- `frontend/src/domains/offers/HyperlaneConsent.tsx` - the hint is now a `group` "Hyperlane consent":
  one plain sentence ("Other players' ships may pass through your ships in these systems while you allow
  it."), the systems as a `list` "Systems on the map" of chips (pin, position in the data face, tile name),
  one muted ruling line ("A route opens only when every other player with ships there allows it." -
  `docs/rules_pax/C_agendas.md`). Visually hidden separators keep the text "103 · Quann, 104", so the
  T-0216 test (`data-testid="hyperlane-consent"`, "103, 104") stays as it was. New `HyperlaneConsentSeal`
  (`PaxSeal` "PAX law") and `HYPERLANE_HUE`.
- `HyperlaneConsent.module.css` - rewritten: a lane-blue 2 px hairline on the left, chips, a muted line.
- `OffersModal.tsx` - only the mount: `icon={<HyperlaneConsentSeal />}` on the frame for the consent offer.
- Map highlight (necessary neighbour, the existing pick hex pulsed every 1.6 s): `MapPick.still?`
  (`state/appStore.ts`), `still` option in `useMapTargets` (`domains/strategy/mapPick.ts`, only added to the
  entry when true), `data-still` + no pointer cursor in `domains/map/components/MapTile.tsx`, and
  `.mapPickHex[data-still]` in `MapTile.module.css`: a still outline with one 0.9 s opacity settle, no pulse,
  no hover fill, removed under `prefers-reduced-motion`. Other map picks are unchanged.
- `HyperlaneConsent.look.test.tsx` (new, 6 cases): seal on the frame, one chip per system in order, the two
  plain lines, the frame's own buttons, the still highlight (`still: true`, hue), and nothing on the research offer.

Tone (docs/ANIMATIONS.md:22-35): the only motion is one slow opacity settle of the map outline; nothing
pulses or loops. One tone (lane blue #38bdf8) for the hairline, pins and map outline. The PAX seal is the
only PAX marker, with its glow removed at this size.

QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` - No errors found; `npx eslint src/domains/offers
src/domains/strategy/mapPick.ts src/domains/map/components/MapTile.tsx src/state/appStore.ts` - No issues found;
`npx vitest --run src/domains/offers` - 16 files, 79 tests passed; extra `npx vitest --run src/domains/map
src/domains/strategy src/state` - 37 files, 237 tests passed.

Stills (`frontend/test-results/T-0220/`; real app, Vite :5391 + `scripts/e2e_server.py` :8391, solo game after
"Skip setup (random)", the consent offer injected by Playwright routes on `web-data` and `/bot/offers`, script
piped to `node -` so no file was written; both servers stopped): `01-table-consent-and-highlight.png`,
`02-consent-prompt.png`, `03-map-highlight-closeup.png`, `04-table-after-answer.png` (after "Don't use": 0
still hexes, no consent group). Systems 102/205/208 are empty tiles, so the chips read "Empty System".

Skipped: `npm run build` (no asset or Vite change); backend QA (no backend change).

For the orchestrator:
- I touched three files outside `domains/offers` (`appStore.ts` type, `mapPick.ts`, `MapTile.tsx/.module.css`).
  Without them the highlight pulses, which breaks the tone rule.
- The map keyboard layer (`PickTargetsLayer`) still names the targets "Pick Empty System (102)", and the frame
  footer still shows "Focus map targets", even though a pick does nothing here. Both live in shared map/frame
  code; I left them alone. A follow-up could hide them when `mapPick.still` is set.
- "Minimize decisions to see the board" drops the highlight together with the prompt (T-0216 behaviour, unchanged).
