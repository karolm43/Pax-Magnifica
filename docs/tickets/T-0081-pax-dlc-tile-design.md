---
id: T-0081
title: Design the PAX DLC tile and the PAX badge
status: done
owner: designer
scope: frontend
created: 2026-12-05
---

## Goal

Turning PAX on feels like enabling a real expansion: the start screen shows a PAX DLC tile with a clear on/off
state and a short, satisfying activation effect, and the PAX badge in the lobby, the game header and on PAX cards
is one recognisable mark. Purely visual; the behaviour already works after T-0080.

## Context

- Depends on T-0080 (plain switch, badge and markers exist). Read its `## Result` and the file list there.
- Design system `frontend/src/ds/`; motion rules `docs/ANIMATIONS.md`; key moments `docs/rules/R64.md` §64.4-64.5.
- Name: "PAX 1.0" (D9); the expansion merges Absol agendas and Black Spectrum cards — no third-party logos or art.
- Interaction and timing are decided by the orchestrator before start: tile = card-like panel with title, version,
  one-line description and a switch; activation effect under ~600 ms, respects `prefers-reduced-motion`.

- Icon (user decision 2026-12-05): we draw it ourselves as an SVG. One colour (`currentColor`), legible at 12-16 px,
  one or two simple shapes. Motif proposal: a hexagon (map tile) with a laurel wreath or a "P" monogram; no
  third-party logos. Deliver 3 variants on `/dev/fx` (or a dev page) for the user to pick; ship the picked one.
- Name on the tile: "PAX 1.0", subtitle "Pact of Amended eXpansions" (user decision 2026-12-05).

### Orchestrator decisions (2026-12-05, user away overnight — no live pick)

- Icon motif picked by the user: **hexagon (map tile) framed by a laurel wreath**. Ship that as `PaxIcon`
  (`frontend/src/ds/PaxIcon.tsx`, exported from `ds/index.ts`). Still put 3 takes of it (e.g. full wreath, open
  wreath, wreath + small star) on the dev page for a morning review; the shipped one is the designer's best take.
- One shared component **`PaxDlcTile`** (DLC-store feel: card-like panel, icon, "PAX 1.0", subtitle "Pact of
  Amended eXpansions", one-line description, the switch) used in **both** the main menu "Expansions (DLC)"
  section and the lobby `Step_Players` "Expansions (DLC)" section. Keep the existing `Switch` with role `switch`
  and name "PAX" so `MainMenu.test.tsx` keeps passing; the Shard copies picker stays below the tile in the lobby.
- Activation effect (switching ON, and when a guest sees the host's choice turn on): laurel draws itself
  (stroke-dashoffset), a gold light sweep crosses the tile, the hex gives one soft pulse, the tile settles into a
  lit "installed" state (gold border/glow, "Enabled" tag). Total ~900 ms, CSS-only, `--ds-sig-relic` palette.
  Switching OFF: quiet 200 ms fade back to the dim state. `prefers-reduced-motion`: no motion, state change only.
  Do not play the effect on first mount when PAX is already on — only on a real off→on change.
- `PaxBadge` (lobby top bar + game header) shows `PaxIcon` + "PAX 1.0".
- Card mark (user: "the symbol on the card"): `PaxCardMark` renders `PaxIcon` in the card corner, label
  "Changed by PAX" (text-only cards: "Changed by PAX, not automated yet" — keep a small visual hint). Place it on
  every card face that shows a PAX-changed component and is not marked yet (today only `CardPoolBrowser` and
  `PromissoryNoteCard`): action cards, agendas, objectives, relics, exploration, leaders, technologies — wherever a
  component id + variant category is at hand. Grep for the card components; skip a surface if the category is not
  available without logic changes and list it in `## Result`.

## Steps

1. `PaxIcon` SVG (currentColor, legible at 12-16 px) + 3 takes on the dev page (`/dev/fx` or the existing dev page).
2. `PaxDlcTile` with on/off states and the activation effect; wire it into `MainMenu.tsx` and `Step_Players.tsx`.
3. `PaxBadge` with the icon; `PaxCardMark` with the icon, placed on the card faces listed above.
4. vitest: tile renders both states, the effect class appears only on an off→on change, reduced motion skips it,
   badge renders, the card mark renders on a changed card and not on an official one. Update the
   `PaxCardMark.test.tsx` labels.

## Done when

- Visual review by the user passes; tests, tsc, eslint, build green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed>
npx vitest --run src/domains src/shared src/pages src/ds
npm run build
```

## Out of scope

- Any logic, store or API change; backend; `docs/rules/*`.

## Progress

- Done: `frontend/src/ds/PaxIcon.tsx` (3 takes, `open` ships), `shared/ui/PaxDlcTile.tsx` + css + test,
  wired in `pages/MainMenu.tsx` and `domains/setup/steps/Step_Players.tsx`; `PaxBadge` and `PaxCardMark`
  (icon, `corner` prop, "Changed by PAX" labels) + tests. Targeted vitest green.
- Done: card mark on hand tiles + detail cards, `/dev/ui` "PAX DLC" section, temp render script deleted, full QA.

## Result

**Icon.** `frontend/src/ds/PaxIcon.tsx` (exported from `ds/index.ts`): flat-top hex (map tile) + laurel, one
colour (`currentColor`), geometry computed from one bezier branch mirrored. Three takes: `open` (ships, default),
`wreath` (full wreath), `star` (wreath + four-point star). I shipped `open` and not the full wreath because at 12-16 px
the full wreath closes into a ring around a dot, while `open` keeps a readable hex and branches (checked in
Playwright screenshots at 12/14/16/24/48/128 px). All three are on **`/dev/ui` → "PAX DLC"** for the morning pick:
to switch, change the `variant` default in `PaxIcon`.

**Tile.** `frontend/src/shared/ui/PaxDlcTile.tsx` + `.module.css`: icon well, "PAX 1.0", "Pact of Amended
eXpansions", one-line description, the `Switch` (`role=switch`, name "PAX", gold track when on), and an
"Enabled"/"Off" tag. Off→on plays `data-fx="activate"` for 900 ms (CSS only: stems draw with stroke-dashoffset,
leaves pop in one after another, a gold sweep crosses the tile at 160-760 ms, the hex pulses at 420-780 ms, the tile
flares then settles lit). On→off sets `data-fx="deactivate"` for a 200 ms fade. Nothing plays on first mount,
under `prefers-reduced-motion` or in admin fast mode (`useMotionPolicy`); the CSS also has a reduced-motion block.
Used in `pages/MainMenu.tsx` (Expansions (DLC)) and `domains/setup/steps/Step_Players.tsx`. In the lobby, a
guest's tile follows `role.pax`, the same source as the badge, so the guest sees the activation when the host
turns PAX on. The Shard copies picker stays below the tile and is still gated by the local `pax`, as before.

**Badge / mark.** `PaxBadge` = icon + "PAX 1.0". `PaxCardMark` = icon on a 20 px gold disc, `role="img"`,
label "Changed by PAX". Text-only cards get "Changed by PAX, not automated yet" plus a dashed ring and a dot. A new
`corner` prop pins the mark to the top-right of a `position: relative` card.
Placed on: hand-dock tiles (`HandCard`, corner, all tile kinds + frontier; `.card` got `position: relative`),
the frontier quick view, `ActionCardDetailsCard`, `SecretObjectiveCard`, `ObjectiveDetailsCard`, `RelicCard`
(fake relic → `explores`), `LeaderDetailsCard`, `TechCard`. Already marked before: `AgendaCard`, `LawCard`,
`GameStateAgenda`, `CardPoolBrowser`, `PromissoryNoteCard`.
**Not placed:** `ExplorationCardDetailsModal`, a deck/discard list built by `CardDetailsModal` +
`cardDataProcessor`. It would need a category threaded through the shared model, so I left it.
`ObjectiveDetailsCard` always uses `public_objectives`, because its data is `publicObjectives`.

**Files.** New: `ds/PaxIcon.tsx`, `ds/PaxIcon.test.tsx`, `shared/ui/PaxDlcTile.{tsx,module.css,test.tsx}`.
Changed: `ds/index.ts`, `shared/ui/PaxBadge.{tsx,module.css,test.tsx}`,
`shared/ui/PaxCardMark.{tsx,module.css,test.tsx}`, `pages/MainMenu.tsx`, `pages/DevUiPage.tsx`,
`domains/setup/steps/Step_Players.tsx`, `domains/game-shell/components/BottomHandDock/{HandCard.tsx,
HandCard.test.tsx,BottomHandDock.module.css}`, `domains/cards/components/{ActionCardDetailsCard,
LeaderDetailsCard}.tsx`, `.../SecretObjectiveCard/SecretObjectiveCard.tsx`,
`.../ObjectiveDetailsCard/ObjectiveDetailsCard.tsx`, `.../TechCard/TechCard.tsx`,
`domains/player/components/Relic/RelicCard.tsx`.

**QA (frontend/).**
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint <20 changed files>`: no issues.
- `npx vitest --run src/domains src/shared src/pages src/ds src/styles`: 1514 passed, 1 failed. The failure is
  `src/styles/minFontSize.test.ts` on `domains/player/components/Leader/CompactLeader.module.css:123 font-size: 9px`.
  That file is unmodified at HEAD (last commit 8aecd145), so the failure already exists there and is not from
  this ticket. My own 10 px tag was also flagged in that run and is now fixed to 11 px.
- `npm run build`: built (only the usual chunk-size warning).

**Skipped.** Backend QA (frontend-only change). e2e not run. No visual check of the main menu or lobby with a live
backend: the tile was checked on `/dev/ui` through a temporary Vite server and Playwright screenshots of the
off, mid-activation and on states.

**For the orchestrator.** (1) Icon pick: `open` ships, two other takes are on `/dev/ui`. (2) The
`CompactLeader.module.css` 9 px font floor failure is outside this ticket. (3) The existing `act(...)` warning in
`MainMenu.test.tsx` comes from the store update after the click. It is a warning, not a failure, and I did not
compare against HEAD.

### Orchestrator follow-up (2026-12-05)

- User picked the star-crowned take: `PaxIcon` default `variant` is now `star`; the star flashes on activation
  (`starFlash`, 470-890 ms, inside the 900 ms effect; off under reduced motion). Test: `PaxIcon.test.tsx` default take.
- Fixed the pre-existing 9 px `.allianceTag` in `CompactLeader.module.css` (11 px floor guard).
- QA: tsc clean, eslint clean, `npx vitest --run src` 257 files / 1696 tests green before the follow-up, touched folders green after.
