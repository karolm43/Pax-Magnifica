# Handoff 2026-12-10 (orchestrator session, ended by the user)

> **For director - FIX NEEDED (user 2026-12-10, orchestrator found it): non-official cards leaked into tests.**
> User rule: the game and its tests use ONLY official content (`assets/enabled_sources.json`: base, pok, codex1-4,
> thunders_edge) or the PAX content the user added. Nobody approved Action Deck 2 (`assets/data/action_cards/acd2.json`,
> source `action_deck_2`, part of the 2026-10-22 bulk data import `2c58321c` together with other homebrew decks).
> Leaks (aliases that exist only in disabled decks), found by scanning `tests/`, `src/`, `scripts/`, `frontend/`:
> - `tests/test_web_data.py:1135,1142` - `bounty` (ACD2) in the God-Mode hand next to official `blitz`, `coup`
>   (added `0b104e9d`, 2026-11-05). It now fails with 422 because T-0307's new pause checks the hand.
> - `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.publicActions.test.tsx:213,215` -
>   `sabotage1_acd2` used as the played card ("Red played Sabotage"); should be the official `sabotage`.
> - `frontend/src/pages/DevUiPage.tsx:1296,1303` - `ancient_trade_routes`, `unexpected_strategy` (ACD2) as card ids.
> - `tests/test_components.py:20-230` - synthetic fixture card named `amendment` (ACD2 name, fake `source: base`).
> Not leaks: `revolution`/`prophecy`/`terraforming_initiative` (official agendas, alias collision), chronicle keys
> (`betrayal`, `tactical_retreat`), `bsp_*` (Black Spectrum variant mapping), `unchart_space` (asserts absence).
> Wider: `frontend/src/entities/data/actionCards.ts` mirrors all 775 cards of every deck (inherited from `ti4_web`).
> Suggested ticket: replace the four leaks with official cards and add a guard test that fails when a test or
> `src/` references an action-card alias outside the enabled sources (and PAX). T-0307 must NOT add an engine
> tolerance for unknown hand cards (user stopped it); `test_set_player_hand_endpoint_populates_hand` stays a known
> failure until this ticket lands.

# 0. Text-vs-code + window/pause batch - committed, tree clean, nothing runs (2026-12-10)

## Stan
Today's batch is in `main` (`a497249e`..`a22693a5`), working tree clean except the director's untracked tickets; nothing runs.
T-0304 blocked on a UI pick, T-0299 + T-0310..T-0318 unstarted. Red at HEAD: `test_web_data.py::test_set_player_hand_endpoint_populates_hand`
(non-official `bounty`, top note), `test_demo_map` (graphics outside repo); flake `test_rulings_leaders.py::test_a_hero_is_purged` (passes alone).

## Zrobione
- Committed: T-0285, T-0296..T-0298, T-0300..T-0303, T-0305..T-0309, T-0314, PROGRESS block 41 - per-ticket detail in `git log --oneline -20`.
- `1985b5a7` deferred T-0304 (space-area pick missing in `Construction.tsx`); director wrote T-0310..T-0313, T-0315..T-0318 + QUEUE rows.

## Do zrobienia
- T-0299 font guard in `frontend/src/styles/minFontSize.test.ts`: fixtures in T-0297 `### Attempt 2`; must accept
  `max(var(--text-data), <x>em)` and same-line `font-floor-exempt`, `.tsx` included.
- Then T-0310 (scribe) -> T-0311 -> T-0312 -> T-0313; T-0315 -> T-0316 -> T-0317/T-0318; T-0294 re-shoot -> window fixes -> T-0257.
- Restart the backend before manual testing (new pauses, combat, hero changes).

## Decyzje
- T-0307 gets no tolerance for unknown hand cards; the ACD2 cleanup ticket (top note) is the director's to plan first.
- Reviewer mandatory before commit - caught 4 real bugs today (T-0302 Time Warp areas, T-0301 SWA2/Nekro order, T-0307 bounty regression).
- No ticket, by decision: Sundered `destroy_intruders` gap, no Scramble window without hits, `core/actor.py:298` speaker fallback;
  verified-FALSE suspects live in `docs/tickets/T-0285-text-vs-code-overnight-review.md:70-85` - do not reopen.
- QUEUE.md is co-edited by the director - `git diff` before staging; PowerShell `Set-Content` adds a BOM.

## Otwarte pytania
- Raid Formation recompute on a Scramble reroll - no ruling exists.
- Strategy-phase start not gated by the reaction pause (Manipulate Investments, Summit); `R54.md` records it as not gated yet (open follow-up).
- Second hero KeyMoment at the round-end purge - `frontend/src/domains/battle/components/keyMoments.ts:331-340`.
- Window-audit checker flags deliberate "Show full text" clamps (Circlet of the Void) - skip? ⚠️ ASSUMPTION: intentional, unsourced.
- Predictive Intelligence has no card-lab save; flow-coverage rejects generic tech keys.
- T-0309: HOLD rewinds action cards only, component reactions slip (19 official / 18 PAX); tech `htp`/`gr` unreachable.

## Pliki
untracked `docs/tickets/T-0310`…`T-0318`, `docs/tickets/QUEUE.md`, `docs/handoff/ACTIVE.md`; committed paths via `git log --name-only`.

## Director 2026-12-10 - user decisions
- Trailer: stopped for now (user 2026-12-10); do not touch `frontend/trailer/**`, `docs/trailer/**`.
- Sundered `unit_ops.destroy_intruders` without X-89 / Metali Void Shielding: stays a known gap, no ticket (user 2026-12-10).
- Action-card slips `abs` + `stability` (`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:48-64`): fix (user 2026-12-10).
- Window sweep must also photograph `pendingOffers=deal` and `pendingOffers=pools` (`WINDOWS.md:424-430`) (user 2026-12-10).
- Tickets: T-0307 (protective pause at agenda start + strategy-card return; after T-0300/T-0301), T-0308 (fuzz key:
  `_POOL_INPUT_KEYS` used `t/f/s` instead of `tactical/fleet/strategic`, offer class masked by `pendingWindow`; new
  Predictive Intelligence flow). T-0294 now rebuilds the flows index first.
- User 2026-12-10 ("tak"): (a) protective pause before the roll for the 16 die-roll-closed action cards
  (`ACTION_CARD_WINDOWS.md:66-105`); (b) extend the window-reach audit from action cards to promissory notes,
  leaders, abilities, technologies, relics (find and record only).
- User 2026-12-10: start-of-combat-round window follows `R_space_combat.md:11-12` (round 1 = one window with start of
  combat and "before AFB", before AFB; later rounds before Announce Retreats) - replaces the 2026-11-15 ROLL-step
  decision (`R53.md:267`). Pause length 10 s, bluff auto-pass with a random timer + Pass button (54.13).
- Tickets written: T-0309 audit other components, T-0310 rules (scribe), T-0311 window before AFB, T-0312 pause
  points + invasion gates, T-0313 PAX Ghost Squad self-commit (`R_abilities.md:65`), T-0314 UI default 10 s.
  Then T-0315 rules (54.17 ordered plays, Parley, PS initiative), T-0316 queued plays backend (large), T-0317 queued
  plays UI, T-0318 Parley all committed + PS initiative test. Next free ticket: **T-0319**.
- User decisions 2026-12-10 (later): (1) plays in one protective pause are COLLECTED and resolved after it in rule
  order (`R_abilities.md:36-37, 69-73`: action = initiative from the active player, strategy/agenda = speaker
  clockwise, status = initiative; one per player per pass, a new pause after each resolution, an illegal card returns
  to hand); (2) Political Stability holder keeps the initiative of their lowest kept card (no code change, record +
  test); (3) Parley returns ALL units committed to that planet in this invasion (not only the last batch).
  Closed without a question (moot after T-0312 or matching the card text): Fire Team closing, Ghost Squad/Parley vs
  Space Cannon Defense, Bunker duration (= "this invasion"), Emergency Repairs end/start merge, Fighter Prototype.
- Open question (from `rulings`, not asked yet): Political Stability holder's initiative next round - engine uses the
  lowest kept card (`initiative_zero.py:40-45`), `R_initiative_order.md:13` says only cards chosen in the strategy
  phase count. No source settles it.

## Pliki
`docs/audit/text_vs_code/**`, tickets T-0257/T-0285/T-0296, the 27 files above; committed detail via `git log --name-only`.

# 1. PAX block - closed (`7b133a2f`)

- Done: every decision in `docs/rules_pax/audit_2026-12-08/DECISIONS.md` (K1-K17, H6/H13/H25, Construction Rider
  revised to "no production", Trade Convoys 0 stays legal, Darktalon no second use), X-89 on every destruction
  (T-0226/T-0238/T-0239/T-0240, `src/core/destruction.py`), the user's relic texts (The Silver Flame, Metali Void
  Armaments, Metali Void Shielding), The Forgotten as the 30th PAX relic, Shard of the Throne copies with own lore,
  The Triad as a pseudo-planet, no mod names in the PAX UI. Tickets T-0226, T-0233-T-0246, T-0249 are `done`.
- QA at the end: backend non-engine 9281 passed, engine legal windows + fuzz 58 passed, `ruff`/`mypy src tests`
  clean, `src.audit` OK, card-text sync OK; frontend tsc / eslint / vitest 2343 / build OK. See the last PROGRESS block.
- Restart the server before manual testing (new state: relic copy numbers, pending destruction; web-data
  `pseudoPlanets`, `relicCopies`; save migration v2).
- Known gap (declared in `C_technology.md` / `C_relics.md`): `unit_ops.destroy_intruders` (Sundered) destroys
  without asking X-89 or Metali Void Shielding - needs an engine design ticket if the user wants it.
- Follow-ups (not urgent): remote Trrakan rolls have no visual cue in the battle panel (design ticket); the bot
  lands only one infantry of several (Claire Gibson); Lost Star Chart vs Nexus Sovereignty (`movement_paths.py:226`);
  one central "cannot be placed" predicate for the DMZ; `DetailsCard.Section` `timing` prop; T-0087 player-facing
  errors; phase 6 (the user's manual PAX game); the base + PoK + Thunder's Edge rulings audit (the user runs it in
  another chat).

# 2. Trailer block - paused (second chat, Polish notes below kept as written)

## Stan
Blok trailera (T-0250, ujęcia live) zatrzymany przez użytkownika; ocena jakości: „okropny poziom”. Jedyny przyjęty klip: `trailer-out/20-nova-seed-live.mp4`.
Co poszło źle: builder iterował wolno, orchestrator stopował po każdym ujęciu; wczesne klipy to wycinki dev-page (mała mapa, brak sceny portretu), migotanie z przeładowań, HUD i scrollbary w kadrze, złe kadrowanie — user łapał błędy pierwszy.
## Zrobione
- `1ec31d3a`: harness T-0247 (`frontend/trailer/`, `npm run trailer:capture`, `&clean=1`, seeded `Math.random`, 1920x1080 30 fps).
- Letnev Void Transference (czarne prostokąty): `BoardShadows` + `getColorAlias` w `HeroBoardFxLayer.tsx`, guard `redrawnHeroMarks.test.tsx`.
- `docs/trailer/SCENARIUSZ.md` (35 ujęć, teksty, „Victory” 2:40→3:13, ~4:46) + `NAGRYWANIE.md`; T-0248 plan bety online.
- Niezacommitowane: `frontend/trailer/{live/,fixtures/,live.trailer.ts,paths.ts}`, zmiany w `capture.trailer.ts`, `shots.ts`, `playwright.trailer.config.ts`, `NAGRYWANIE.md`, T-0250.
## Do zrobienia
- Czekać na decyzję użytkownika (niżej); nie nagrywać bez niej.
- `## Result` w T-0250 (76–153) to stan sprzed zatrzymania — zweryfikować, nie ufać.
- Potem jeden strzał z pełnej gry (populowana mapa, portret, H) obejrzany klatka po klatce, dopiero kolejne wg `SCENARIUSZ.md` §Ujęcia.
## Decyzje
- Live = headed Chromium + CDP `Page.startScreencast` (headless ~13 fps, headed 42–46); scena gotowa przez API/offer, nie przez sen.
- Klipy z dev-page tylko jako krótkie zbliżenia, brzydki klip wypada (`SCENARIUSZ.md` §Zasady jakości); `trailer-out/` zostaje git-ignored.
## Otwarte pytania
- Kto nagrywa: Opus live bezpośrednio (user: „opus medium”), czy user sam np. OBS wg `SCENARIUSZ.md`? Blokuje wszystko.
- Czy harness DeepSeeka zostaje, jeśli tempo się nie poprawi? ⚠️ ASSUMPTION: user dopuszcza samo `SCENARIUSZ.md`.
- Adres strony (ujęcie 32) — brak domeny, ta sama luka co T-0248.
## Pliki
frontend/trailer/{capture.trailer.ts, shots.ts, playwright.trailer.config.ts, live.trailer.ts, paths.ts}
frontend/trailer/live/{capture.ts, api.ts, ports.ts} · frontend/trailer/fixtures/muaat-nova.ts
frontend/src/domains/map/components/layers/HeroBoardFxLayer.tsx
docs/trailer/{SCENARIUSZ.md, NAGRYWANIE.md}
docs/tickets/{T-0247-…, T-0248-…, T-0250-…}
