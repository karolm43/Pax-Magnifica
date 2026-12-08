---
id: T-0216
title: Hyperlane Development Program consent offer carries its source and systems; the prompt shows them
status: done
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

When the Hyperlane Development Program law asks a player whether other players' ships may pass through their ships
in empty systems, the prompt names the law and the systems it concerns, and the map highlights those systems while
the prompt is open.

## Context

- Follow-up of T-0214 step 2; decision there: option 2, a standing consent per player (ruling
  `docs/rules_pax/C_agendas.md` `## Hyperlane Development Program`: "Each player may let other players' ships pass
  through their ships in those systems, and the route opens only when every other player with ships there allows
  it").
- Today the consent offer (`src/core/hooks/agendas_pax_4.py:1105-1133`, `hyperlane_allow_pass`) registers no
  `covers=`, so `OfferView.source` is empty, and the view has no systems (`src/api/routers/offers.py`). Analysis in
  `docs/tickets/T-0214-pax-military-support-hyperlane-prompts.md` `## Decision`.
- Prompt today: generic optional offer, `frontend/src/domains/offers/AbilityPrompts.tsx:87`.

## Steps

1. `src/core/hooks/agendas_pax_4.py` — give the consent hook its `covers=` (the law's component key) so the offer
   view carries `source`; add the systems (the decider's ships in non-anomaly systems without planets) to the offer
   context.
2. `src/api/routers/offers.py` — expose `systems: list[str]` on `OfferView` when present (optional field).
3. Frontend: the Hyperlane consent prompt names the law and lists the systems; the map highlights them while the
   prompt is open (reuse an existing highlight).
4. Tests: an API test in `tests/test_pax_agendas_4.py` (offer has source + systems);
   `+frontend/src/domains/offers/HyperlaneConsent.test.tsx`.

## Done when

- The consent prompt names Hyperlane Development Program and the systems, and the map shows them.
- Tests: the API test and the vitest file pass.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_tickets.py
uv run ruff check src/core/hooks/agendas_pax_4.py src/api/routers/offers.py
uv run mypy src/core/hooks/agendas_pax_4.py src/api/routers/offers.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers
npx vitest --run src/domains/offers
```

## Out of scope

- Per-passage consent (option 1 of T-0214); movement rules; other agendas.

## Result

### Changed files

- `src/core/hooks/agendas_pax_4.py` — `hyperlane_allow_pass` now registers `covers="agendas:absol_hyperlane"` (so the offer carries `source`, and the header becomes the law's name + "Law" from the assets). Adding `covers` makes the hook subject to variant gating, so it also declares `variant=PAX` (the law only exists in PAX; without it the hook went inactive). `hyperlane_for_permissions` puts `systems: _hyperlane_place_systems(state, pid)` into each consent trigger's `ctx` — the decider's ships in systems with no planets and no anomaly.
- `src/core/offers.py` (**not in `## Steps`; necessary neighbour**) — `offer_view` copies `ctx["systems"]` to the view as an optional `systems` key (only when non-empty). The router can only read what `offers_view` returns, so the field had to be added here.
- `src/api/routers/offers.py` — `OfferView.systems: list[str]` (`Field(default_factory=list)`), empty when the decision names no systems.
- `frontend/src/api/useOffers.ts` (**not in `## Steps`; necessary neighbour**) — optional `systems?: string[]` on the frontend `OfferView` type (the mirror of the API field).
- `frontend/src/domains/offers/HyperlaneConsent.tsx` + `.module.css` (new) — `isHyperlaneConsent` (law source + non-empty systems, so the law's research offer is untouched), `systemLabel` (`"103 · Quann"`, position only when the tile is unknown), and `HyperlaneConsentHint`: one accent-bordered line naming the systems; `useMapTargets` registers them in the existing map-pick highlight for the prompt's lifetime (onPick is a no-op — the answer is Accept/Decline).
- `frontend/src/domains/offers/OffersModal.tsx` — `OfferDock` renders the hint above the fields when the offer is the Hyperlane consent; the existing `DecisionFrame` title already shows the law.
- `frontend/src/domains/offers/HyperlaneConsent.test.tsx` (new) — law name, systems line, map highlight, highlight removal on close, and no hint/highlight on the research offer of the same law.
- `tests/test_pax_agendas_4.py` — `test_hyperlane_consent_offer_carries_its_source_and_systems`: real `GET /offers` over `create_app` proves `source`, `name`, `kind`, and `systems == ["103"]` (a planet system with the decider's ship is excluded), plus the empty default for a player without ships. The app (and its `GET /offers`, which binds the game's registry through `AppContext.registry`) lives inside the `bound_registry` block, so the module leaves the previous registry bound — see the review round below.

### Review round: registry leak into `test_offers.py`

- Reported: `tests/test_pax_agendas_4.py tests/test_offers.py` failed at `tests/test_offers.py:67` (Duranium Armor's offer not mandatory). Confirmed in the working tree; the pair passes on clean HEAD `f26a7e61`.
- Cause: my new API test created the app *after* leaving `with bound_registry(pax_registry)`. `AppContext.registry` (called by `GET /offers`) binds the game's PAX registry globally and never unbinds; the next module's first test (`test_offers`, which does not request its own registry) then resolved hooks against PAX, where the official Duranium Armor hook is off. Probe: `ctx.registry` leaves `rules_hooks.bound_registry().content_set == "pax-1.0"`.
- Fix: the app, the requests and `close_client` now run inside the same `bound_registry(pax_registry)` block, so exiting restores whatever the worker had before. No binding is added after my test (nothing hides a foreign leak).
- Verified: probe after the fix shows the pair green (`63 passed`); `tests/test_offers.py` alone still `46 passed` with `tests/test_cooperative.py`; `-n 6 --dist loadfile` trio `71 passed`.
- **Known pre-existing failure, not caused here**: bare `-n 6` (default `--dist load`) of the requested trio still fails `test_offers.py::test_infantry_ii_*` — reproduced identically in a clean worktree at HEAD `f26a7e61` (`2 failed, 68 passed`). Probe on a failing worker: those tests run with `rules_hooks.bound_registry() is None`, and the `infantry_ii` hooks are gated by `variant_active`, so they only fire with an official registry bound. The tests rely on module order (an earlier test in `test_offers.py` binds official); with per-test distribution a fresh worker gets `None`. Out of this ticket's scope (`tests/test_offers.py` untouched); hiding it would mean leaving a registry bound after my test, which the review explicitly forbids.

### QA

- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_tickets.py` — `52 passed`.
- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_offers.py` (review pair) — `63 passed`.
- `uv run pytest -q tests/test_pax_agendas_4.py -k hyperlane` — `6 passed`.
- `uv run pytest -q tests/test_offers.py tests/test_cooperative.py` (extra, `offer_view` neighbour) — `46 passed`.
- `uv run pytest -q -n 6 --dist loadfile tests/test_pax_agendas_4.py tests/test_offers.py tests/test_visibility.py` — `71 passed`.
- `uv run pytest -q -n 6 tests/test_pax_agendas_4.py tests/test_offers.py tests/test_visibility.py` — red on `test_infantry_ii_*` (`bound_registry is None`); identical on clean HEAD `f26a7e61` — see the review round.
- `uv run ruff check src/core/hooks/agendas_pax_4.py src/api/routers/offers.py` — `No issues found`; same for `src/core/offers.py` and `tests/test_pax_agendas_4.py`.
- `uv run mypy src/core/hooks/agendas_pax_4.py src/api/routers/offers.py` — `No issues found`; also with `src/core/offers.py` added.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — `No errors found`.
- `npx eslint src/domains/offers` — `No issues found` (also `src/api/useOffers.ts`).
- `npx vitest --run src/domains/offers` — `PASS (73) FAIL (0)` (the 3 new cases included).

### Anti-vacuity

- Backend: reverted the production change (removed `covers=`/`variant=PAX` and the `systems` ctx) and ran the new API test → failed at `tests/test_pax_agendas_4.py:1434` with `assert '' == 'agendas:absol_hyperlane'`. Restored `covers`/`variant` but kept `systems` out → failed at `:1437` with `assert [] == ['103']`. Restored both → `1 passed`.
- Frontend: commented out the `isHyperlaneConsent(offer) && <HyperlaneConsentHint .../>` line in `OffersModal.tsx` → `HyperlaneConsent.test.tsx:37` failed (`Unable to find an element by: [data-testid="hyperlane-consent"]`) and `:46` failed (`expected undefined to deeply equal [ '103' ]`), while the research-offer case stayed green. Restored the line → `PASS (73) FAIL (0)`.

### UI for the designer

- The consent offer is the ordinary `DecisionFrame` in the decision column: title **Hyperlane Development Program**, badge **Law**, the law's full card text (collapsed past 160 chars), buttons **Never ask / Don't use / Allow other ships through yours** (the use label comes from the hook label).
- New element: `HyperlaneConsentHint` directly under the card text and above the fields — a left-accent-bordered strip (`--ds-accent`, `rgb(var(--ds-accent-rgb) / 0.1)`, 6 px radius) with a 14 px `IconMapPin` and one 12.5 px semibold sentence: “Other players' ships may pass through your ships in **103 · Quann, 104** while you allow it.”
- While that strip is mounted the map-pick layer glows exactly those hexes (hue `#38bdf8`) and dims the rest of the board, like every other map window; clicking a hex does nothing, since the answer is the footer buttons. The glow disappears when the offer is answered or the column is hidden behind the “+N” pill.
- No new animation, icon motion or colour beyond that strip; the system names reuse the map's tile names with the position first.

### Skipped checks / open questions

- No full-suite run and no `tests/engine/` (untouched; ticket asks only for the targeted files).
- `tests/factions/test_flows_absol.py` not touched: the coverage guard only tracks faction components, not agendas; the API proof lives in `tests/test_pax_agendas_4.py`.
- Not run: `tests/test_pax_ruling_coverage.py` / `tests/pax_rulings_status.json` (untracked work of the parallel rulings lane).
- The bare `-n 6` trio is red on `test_infantry_ii_*` in this tree and on clean HEAD — a pre-existing `test_offers.py` isolation bug (`bound_registry is None`), documented in the review round above.
- Open question: `systems` is a snapshot from law resolution, so a later board change before the player answers would leave it stale — accepted for a prompt that blocks the table at that moment (per T-0214 option 2).

