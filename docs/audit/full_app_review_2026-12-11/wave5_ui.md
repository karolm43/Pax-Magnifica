# Wave 5 — UI playability / readability (T-0342 step 5)

HEAD: `0f95b307` (`git rev-parse --short HEAD`; "Hand and reaction banner show a play queued
during a pause (T-0317)").
Tree note: the working tree is dirty (parallel T-0353 work). All line numbers below are HEAD
locations (verified with `git show HEAD:<file>` where the file is dirty: `src/core/action_cards.py`,
`src/core/card_draw.py`, `src/core/activity.py`, `describeActivity.tsx`). The dirty diffs touch none
of the cited suspect lines; two exceptions are flagged inline (a new quiet prefix and a new
`queued_played` Activity case exist only in the working tree).

Method: suspect-by-suspect confirm/refute with file:line citations. Suspects, not findings — no
runtime playtest was run (per task bounds). Counts in §6 are a regex count over the TS mirror text
(see the method note there).

## 1. Raw ids/codes in core messages — CONFIRMED (one site refuted as player-facing)

Backend `ValueError` texts carrying raw card/player ids reach the player as HTTP 422 `detail`.
The humanizing middleware (`src/api/app.py:246-264`) runs only on 403/422 JSON (`src/api/app.py:251`)
and swaps **player ids only**: `src/core/error_text.py:8-9` states the narrow scope ("only PLAYER
ids … card/planet/tech ids are described by the throwing code"). So player-id messages are
mitigated on the HTTP error path; card ids never are.

Confirmed sites (HEAD line numbers):

- `src/core/action_cards.py:64,67,70` (`card_inputs`: "Unknown player: {player_id}",
  "You do not have the action card {card_id}.", "Unknown action card: {card_id}") and the second
  family at `:350,355,361,376` (`play_action_card`).
- `src/core/card_draw.py:135,152,191,215,241,258,276,307,328,344,372,378` — e.g. `:152` "The action
  card {card_id} is not on Data Skimmer.", `:191` discard-chosen, `:241`
  `sorted(missing)` list repr, `:372` "{from_id} has no action cards." Called from hooks/effects
  during plays, so the raw card id lands in the 422 detail.
- Frontend mirror of the same fault: `HandCard.tsx` `useCardLabel` falls back to the raw id as the
  tile name (`frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx:118,122,125,130,137,143`),
  so an unmirrored id shows as e.g. the alias itself.

Refuted as player-facing: `src/core/visibility.py` `fill_hidden` raises (`:404,407,411,414,418,425,446,450`
on HEAD, e.g. `f"fill_hidden: unknown player {player_id!r}."`), but its only production caller is
the bot layer (`src/engine/simulate.py:240`) plus tests — no HTTP route surfaces it. Internal
diagnostics only.

Owner: **T-0087** (open, builder, backend — `docs/tickets/T-0087-player-facing-error-messages.md:4-7`).
It already lists `visibility.py` (old `:343`) and `card_draw.py:152` as worst offenders
(`:23-27`) and provides the `core/messages.py` helper plan (`:33-34`). The `action_cards.py` sites
above should be added to its list. Note T-0087's scope excludes frontend (`:54`), so the
`HandCard` name fallback belongs to the §2 designer slice.

## 2. Frontend hook error fallbacks — CONFIRMED in part (one path swallowed, not shown)

- `frontend/src/api/fetchJson.ts:12-15`: non-2xx throws `Failed to fetch <label>: <status>
  <statusText>` and discards the body entirely. Labels are internal query names ("technologyForm"
  at `frontend/src/api/useTechnology.ts:36-39`, "technologyAbilities" at `:50-53`). This reaches
  the player verbatim: `TechnologyUseModal.tsx:37` passes `form.error` through `formError`
  (`ComponentUseModal.tsx:146-149`, returns `error.message` unchanged) into the modal.
  Contrast `throwResponseError` (`fetchJson.ts:21-27`), which correctly routes through
  `parseErrorDetail`.
- `frontend/src/api/apiError.ts:28`: non-JSON bodies return raw (`if (raw.trim()) return raw;`) —
  an HTML error page or raw text would be shown as-is. `:38` fallback `` `The request was rejected
  (error ${status}).` `` exposes the numeric code, though the 401/403/404/500 sentences
  (`:34-37`) are player-readable.
- `frontend/src/api/useTechnology.ts:70-79`: `message = raw || \`Error ${status}\``; JSON parsing
  only extracts a **string** `detail`, so a validation-list detail leaves the whole raw JSON
  string as the message; `setNotice(message, "error")` at `:78` shows it. This hook does not use
  `parseErrorDetail` at all.
- `frontend/src/api/useActionCard.ts:367` (`playableQuery`): ``throw new Error(`Error ${response.status}`)``
  discards the body — but no consumer renders this error (no hit in `BottomHandDock.tsx`), so the
  failure is silent (cards simply never become draggable) rather than shown as a code. Same shape
  at `:581`. By contrast `postDiscardExcess` (`:401-408`) returns `` `Error ${status}` `` to
  `BottomHandDock.tsx:206-207`, where it lands in the dock's visible `discardError` state.

Owner: **proposed designer slice** (T-0087 excludes frontend, `:54`) — "Route hook error fallbacks
through `parseErrorDetail`". Files: `frontend/src/api/fetchJson.ts`, `frontend/src/api/apiError.ts`,
`frontend/src/api/useTechnology.ts`, `frontend/src/api/useActionCard.ts`, plus their tests
(e.g. `frontend/src/api/useActionCard.test.ts`). Builder not needed; no backend change.

## 3. "Can't be played now" reason path bypassing `error_text` — CONFIRMED

`HandCard.tsx` renders the engine's playability reason verbatim in two places: the tooltip hint
(`:296`, `` `${name} - can't be played now: ${play?.reason ?? "not available"}` ``) and the popover
footer (`:387`, `Can't be played now: {play.reason}`). `play` is the `PlayInfo` shape (`:54`).

The reasons themselves come from `src/core/action_cards.py` `playability()` (HEAD): hardcoded
clean sentences (`:134,141,153,157,161`), the reaction-window refusal (`:159`, sourced from
`reaction_cards.available`), and raw exception text (`:170`, `entry["reason"] = str(exc)` from
`component_action.play_component_action`). The route returns these in a **200** response
(`src/api/routers/action_cards.py:28-54`; only a `ValueError` from `playability()` itself becomes
422 at `:36-39`), so the humanizing middleware (`src/api/app.py:251`, 403/422 only) never sees
them. Even if it ran, `error_text.humanize` (`src/core/error_text.py:33-41`) swaps player ids
only, not card ids. So exception-derived reasons reach the player unhumanized, card ids included.

Owner: **T-0087** (builder slice). Fix belongs on the backend: humanize the `reason` strings in
the playability route/core (reuse the T-0087 `core/messages.py` helper once it exists), so the
frontend can stay verbatim. Files: `src/api/routers/action_cards.py`, `src/core/action_cards.py`,
`src/core/error_text.py` (+ tests). `HandCard.tsx` needs no change if reasons arrive humanized.

## 4. Generic Activity headline "State updated" and silent-fact exemptions — PARTIALLY CONFIRMED

Mechanics (HEAD):

- Quiet labels: `src/core/activity.py:248-275` `_QUIET_PREFIXES` (26 prefixes, listed below),
  tested by `_is_quiet` (`:294-295`). Quiet commits produce an entry only from diff facts, via
  `_unlabelled_entry` (`:2029-2056`; `action="update"` at `:2052`, `None` when no facts at
  `:2033-2034`, a dedicated tech entry when a tech was gained at `:2036-2049`).
- Unparsed labels: same `_unlabelled_entry` when `_parse` returns `None` (`:2126-2127`). `_parse`
  (`:595`) tries six parsers — flow, strategy, tactical, combat, economy/scoring, agenda
  (`:599-609` on HEAD numbering; working tree shifted). Any label outside those families lands in
  the generic bucket; that set is defined extensionally, not enumerable from the ticket sites.
- Actor: `_unlabelled_entry` receives `_active(before, after)` (`:302-305`), so `actor_id` is the
  active player before/after — usually set.

Labels that fall into the generic bucket by definition (HEAD `:249-274`): `tactical:step`,
`tactical:set-step`, `turn:phase-step`, `strategy:primary-step`, `window:`, `battle:afb`,
`battle:roll`, `battle:assign`, `invasion:bombard`, `invasion:defense`, `invasion:next`,
`space-cannon:pass`, `space-cannon:assign`, `cc:`, `planet-exhaust:`, `hand:`, `decks:`,
`capacity:`, `fleet-pool:`, `production:skip-grant`, `setup:secret`, `setup:custodians`,
`setup:skip`, `setup:reveal-objectives`, `epilogue:`, `exploration:finish`. (The dirty tree adds
`reaction-pause:queue` — not on HEAD.)

Frontend rendering (`describeActivity.tsx:767-771`, `case "update"`): if the actor is set and the
first fact type is in `UPDATE_VERB` (`:279-303`, 22 fact types), the headline is
"`{actor} {verb}`"; else if an actor is set, "Result of {actor}'s action"; **"State updated" only
in the last branch — when `actor_id` is falsy** (`:771`). So the literal string is a narrow
last-resort branch; the broader generic bucket is the "Result of …'s action" / verb-from-first-fact
headlines. Facts still render as lines under the headline, so information is degraded, not lost.
(The dirty tree's new `queued_played` fact case in `describeActivity.tsx` is working-tree only.)

Silent-fact exemptions (HEAD `src/core/activity.py:1624-1634`): a newly-appearing active effect
produces **no `effect` fact** when `data.silent` is set (bookkeeping effects: once-per-action
marks, board-FX areas — comment `:1624-1625`), when `LAWS_BLANK_FLAG` is set, when
`commodities_as_trade_goods` is set (Xander scope), or when the effect is the Supernova effect
(which has its own `supernova` fact). This suppresses only the generic effect fact; the visible
consequences (units, TG, tokens…) still generate their own facts, so a silent effect does not
make its commit invisible.

Owner: **proposed designer slice** (no existing ticket found) — "Name `update` entries from their
facts": extend the `UPDATE_VERB`/actorless fallback in
`frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` (+ its
`describeActivity.*.test.tsx` files), e.g. fall back to the first fact's player/subject instead of
"State updated". An optional builder follow-up would parse more labels in `src/core/activity.py`
(`_parse`/`_QUIET_PREFIXES`); not required for the headline fix.

## 5. Card-text fallbacks

### 5a. "No description available." — REFUTED as currently visible (latent path confirmed)

Four sites render the fallback when a looked-up entry has falsy `text`:
`frontend/src/domains/cards/components/TechCard/TechCard.tsx:109`,
`frontend/src/domains/cards/components/BreakthroughCard.tsx:61`,
`frontend/src/domains/player/components/Relic/RelicCard.tsx:42`,
`frontend/src/domains/game-shell/components/GeneralTechCatalog/GeneralTechCatalog.tsx:217`.
All are guarded: unknown ids return `null` earlier (`TechCard.tsx:77`, `BreakthroughCard.tsx:34`),
and a regex count over the mirrors found **zero** empty/whitespace-only `text` fields in
`tech.ts` (540 text fields), `breakthroughs.ts` (65) and `relics.ts` (152). A variant overlay
could in principle blank a text (`withVariant`, `frontend/src/entities/lookup/variantData.ts:84-92`),
but no such entry was found. Verdict: code path exists, no current entry reaches it.

Owner: none now. Fold a check into the **T-0294** visual sweep; if a case ever appears, a designer
slice owns `TechCard.tsx`, `BreakthroughCard.tsx`, `RelicCard.tsx`, `GeneralTechCatalog.tsx`.

### 5b. Blank popover for unknown action-card id — REFUTED as reachable (latent path confirmed)

`frontend/src/domains/cards/components/ActionCardDetailsCard.tsx:18-21` returns `null` when
`getActionCard` finds nothing. Its render site is the hand popover dropdown
(`HandCard.tsx:374-375`, `<CardDetails …/>` inside `SmoothPopover.Dropdown`), so an unknown id
would open an empty popover shell. Reachability: the lookup is mirror + variant overlay
(`frontend/src/entities/lookup/actionCards.ts:5-8`), and the T-0320 sync guard
(`tests/test_frontend_action_cards_sync.py`) proves the mirror is generated from exactly the
enabled sources the engine deals from — engine hands are a subset. No normal path produces an
unknown id.

Owner: none now; same T-0294 fold-in as §5a. If ever hit, designer owns
`ActionCardDetailsCard.tsx` and `HandCard.tsx` (`CardDetails`, `:152-185`).

### 5c. `legendaryAbilityName: "placeholder"` — PARTIALLY CONFIRMED (real data defect, off-path visibility)

Eight planets carry `legendaryAbilityName: "placeholder"` in both the asset and the frontend
mirror (`frontend/src/entities/data/planets.ts:2630,3081,3381,4386,4775,5317,5692,10970`):
**Desmond, Eko, Ethan, Horace, Jarrah, Lapidus, Lloyd, Widmore** (`assets/planets/<id>.json`,
name field at line 28 in each; `source: "lost_star_charts_of_ixth"`, e.g.
`assets/planets/desmond.json:120`). Desmond has a real ability text ("ACTION: Purge this card to
draw 1 relic…"); the other seven have `legendaryAbilityText: "foo bar"`.

Renderers gate on name+text being truthy, and "placeholder"/"foo bar" are truthy, so the title
would render verbatim if such a planet ever reached a card: `PlanetCardCore.tsx:347-354`
(`:348` guard, `:354` title, falling back to "Legendary ability" only when null), equivalently
`ComponentInfo.tsx:77-86` (`:79`), `planetCardModel.ts:292,320-321`
(`hasLegendaryAbility = !!(name && text)`), and the `Named`/`PlanetBand` sites
(`Named.tsx:188-189,249-251`; `PlanetBand.tsx:101`). But the source is disabled
(`assets/enabled_sources.json:1-9` has no `lost_star_charts_of_ixth`), so no enabled-source game
deals these planets; the frontend `systems.ts` mirror still contains their tiles (e.g. Widmore
at `systems.ts:8289-8300`), so visibility requires a God-Mode/fan-map/dev placement.

Owner: tied to the §6 mirrors decision. If mirrors are trimmed, this defect disappears with them.
If the planets stay, a **builder** data fix needs real names/texts from a source (cannot be
invented here): files `assets/planets/{desmond,eko,ethan,horace,jarrah,lapidus,lloyd,widmore}.json`
+ regenerated `frontend/src/entities/data/planets.ts`.

## 6. Disabled-source entries in the non-action mirrors — CONFIRMED (counts only; needs a user decision)

Method: PowerShell `Select-String` regex `source:\s*"([^"]+)"` over each
`frontend/src/entities/data/*.ts` mirror; "disabled" = source not in
`assets/enabled_sources.json:1-9` (`base, pok, codex1–4, thunders_edge`). Counts are
source-tagged records (for most mirrors one record = one entry; `units.ts` repeats per
color/faction, so read it as records). Reference point: `actionCards.ts` is already clean —
142 records, 0 disabled (T-0320 result, `docs/tickets/T-0320-…md:108-109`).

| Mirror | Records | Disabled-source |
|---|---|---|
| abilities.ts | 282 | 208 |
| agendas.ts | 382 | 317 |
| attachments.ts | 110 | 88 |
| breakthroughs.ts | 65 | 34 |
| explorations.ts | 178 | 98 |
| leaders.ts | 405 | 301 |
| planets.ts | 476 | 317 |
| promissoryNotes.ts | 168 | 128 |
| publicObjectives.ts | 139 | 99 |
| relics.ts | 112 | 88 |
| secretObjectives.ts | 184 | 144 |
| strategyCards.ts | 144 | 132 |
| tech.ts | 540 | 438 |
| tokens.ts | 72 | 45 |
| units.ts | 617 | 492 |

That is exactly the 15 mirrors T-0320 deferred (`docs/tickets/T-0320-frontend-action-card-mirror-from-enabled-sources.md:94-95`:
"a separate ticket if the user wants them trimmed"). Not countable by this method (no `source`
field): `systems.ts` (which does contain disabled-source tiles, §5c), `activeDecks.ts`, `colors.ts`,
`decalIds.ts`, `hyperlanes.ts`, `officialSources.ts`, `strategyCardColors.ts`,
`tileAdjacencies.ts`, `tileCoordinates.ts`, `renderedSpriteDimensions.ts` (`types.ts` has one
spurious type-union match and is not a data mirror).

Owner: **needs a user decision** — this wave lists counts only and proposes no trim. If the user
approves trimming, the slice mirrors T-0320's approach (generator from enabled sources + sync
test): owner builder; files `frontend/src/entities/data/<the 15 mirrors above>`,
`scripts/gen_frontend_action_cards.py` pattern (new generators as needed), `tests/test_frontend_*_sync.py`.

## 7. Stale banner copy claiming hand-dependent auto-pass — REFUTED (already fixed by T-0334)

On HEAD the waiting copy is neutral: `waitingText` (`reactionWindowParts.tsx:13-18`) returns
"You've passed. The window will close on its own." / "Waiting for reactions..." with an anonymous
"Someone asked for more time." suffix, and its doc comment (`:7-12`) states the no-leak rule.
`ReactionPauseBanner.tsx:17-23` likewise documents that passes are private and the banner never
shows who passed or who is still to act; the rendered body (`:106-112`) only shows the viewer's
own standing. `git show b5ff0e31` (T-0334) confirms the old hand-dependent line —
"(the engine passes for you when no card in your hand can react here)" — was deleted in that
commit. **T-0334** is `done` (`docs/tickets/T-0334-neutral-waiting-surface-during-reaction-pause.md:4`,
owner designer). No remaining owner; nothing to fold anywhere.

## 8. Summary

| # | Suspect | Verdict | Owner |
|---|---|---|---|
| 1 | Raw ids in core messages | Confirmed (card ids); `visibility` refuted (bot-only) | T-0087 (builder) + add `action_cards.py` sites |
| 2 | Hook error fallbacks | Confirmed (`fetchJson`, `apiError:28,38`, `useTechnology`); `useActionCard:367` swallowed silently | Proposed designer slice (4 api files) |
| 3 | "Can't be played now" bypass | Confirmed | T-0087 builder slice (backend humanize) |
| 4 | "State updated" / silent facts | Partially (literal string actorless-only; 26 quiet labels listed; silent = no `effect` fact only) | Proposed designer slice (`describeActivity.tsx`) |
| 5a | "No description available." | Refuted as visible; latent | T-0294 sweep fold-in |
| 5b | Blank popover, unknown id | Refuted as reachable; latent | T-0294 sweep fold-in |
| 5c | `placeholder` legendary planets (8) | Partially (defect real, visibility off-path) | Mirrors decision (§6) or builder data fix |
| 6 | Disabled-source mirror entries | Confirmed (counts in §6) | User decision; then builder (T-0320 pattern) |
| 7 | Hand-dependent auto-pass banner copy | Refuted — fixed | T-0334 (done) |

