# Handoff 2026-12-09 (audit fix batch)

> **Director 2026-12-09, later:** the audit fix batch is committed and green - see `# 0.` below. The trailer is
> committed (`f0ce2fc5`) and paused. Testing tools shipped (user decision 2026-12-09): card lab T-0281/T-0282,
> bug report -> regression case T-0283, text-vs-code review T-0284/T-0285 (T-0285 runs overnight with T-0257).

Other workstreams: PAX block (closed, committed) below; trailer block (second chat) - its files stay untouched.

# 0. Audit fix batch - only T-0285 output and T-0296 font sizes uncommitted (2026-12-09)

## Stan
T-0266..T-0295 committed and green (corpus 31/31, seed 78 only alone); nothing runs - greedy games wait for every fix ticket.

## Zrobione
- Committed: T-0288 `e9c5656`, T-0289 `26aed5d`, T-0290 `4b41e13`, T-0291 `5ad78b6` (PROGRESS 138 -> 17 KB, archive now LF), T-0292 `44e4901`, T-0293 `34bb5767`, T-0295 `fd4d6bc` (guard `ds/fontFloor.test.ts`), plan `cb1aeec`.
- Uncommitted: untracked `docs/audit/text_vs_code/**` (180 tables + `SUMMARY.md`, T-0285 `status: review` with `## Result`, QUEUE still `open`); 27 files in `frontend/src/domains/{battle,invasion,movement,exploration,game-shell}/**` = T-0296 (101 sizes, `## Progress`, no `## Result`, `status: open`).

## Do zrobienia
- T-0285: reviewer + eyeball SUMMARY, `done`, commit the 181 files with the ticket.
- T-0296: clear its two side-effects (`.unitTag` clipping `BattleOverlay.module.css:858`, bare `<small>` `HeldPlayBanner.module.css:48` + 20 `... small` rules), re-run tsc/eslint/vitest/build/audit, `## Result`, commit.
- Then T-0297 -> T-0298 (designer, serial; `/usage` 14%) -> T-0299 (guard; `styles/minFontSize.test.ts` still 11 px); in parallel T-0300 -> T-0301..T-0305; T-0306 after T-0298 -> T-0294 -> window-fix tickets -> T-0257 PAX 3/4p.

## Decyzje
- 12 px floor everywhere, exempt zoomable map world / Dev pages / text in images (user): T-0295 -> T-0296..98 -> T-0299 -> T-0294.
- No fuzz or greedy until every fix ticket is committed (user 2026-12-09), window fixes included; T-0257 is last in QUEUE.
- `docs/audit/text_vs_code/pax/` = PAX content set, 576 of 855 components identical to official - not PAX bugs; T-0294 fixes follow its `## Context`. Next free ticket: **T-0300**.

## Director 2026-12-09 (evening) - T-0285 suspects resolved into tickets
- T-0296 actually has its `## Result` (status `review`, verified: 0 sub-12 px left in its folders) - commit it with T-0285.
- User decisions: Reclamation = both structures; a missing one comes from the board (system without own command token), else skipped. Card text beats our summaries. No known gaps left (Scramble on AFB, hero purge at round end).
- Tickets: T-0300 rules (scribe) -> T-0301 Scramble on AFB, T-0302 hero purge at round end (Nomad + official Letnev), T-0303 Reclamation, T-0304 board sources in space areas, T-0305 Incursion one breach (director reading of "that breach"), T-0306 tutorial copy (after T-0298). T-0297 got ExtraDicePicker `<small>`; T-0299 now extends `styles/minFontSize.test.ts` instead of a third guard.
- Verified FALSE (no ticket): fire_team, nekrohero, f_researched (user decision 2026-11-14, `R62.md:42`), arbiter, the_tribuni, deepwrought_mech, absol_naaz_mech_space; PAX objective thresholds match the card text (one shared constant; the "6 differ" note was wrong). Crown of Thalnos law: removed in PoK.
- Not a gap by decision: no Scramble window on a roll with no hits (T-0300 records it). `core/actor.py:298` speaker fallback stays. 798 `unclear` rows = packet gaps; improving `src/audit/text_vs_code.py` unqueued. Next free ticket: **T-0307**.

## Director 2026-12-10 - user decisions
- Trailer: stopped for now (user 2026-12-10); do not touch `frontend/trailer/**`, `docs/trailer/**`.
- Sundered `unit_ops.destroy_intruders` without X-89 / Metali Void Shielding: stays a known gap, no ticket (user 2026-12-10).
- Action-card slips `abs` + `stability` (`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:48-64`): fix (user 2026-12-10).
- Window sweep must also photograph `pendingOffers=deal` and `pendingOffers=pools` (`WINDOWS.md:424-430`) (user 2026-12-10).
- Tickets: T-0307 (protective pause at agenda start + strategy-card return; after T-0300/T-0301), T-0308 (fuzz key:
  `_POOL_INPUT_KEYS` used `t/f/s` instead of `tactical/fleet/strategic`, offer class masked by `pendingWindow`; new
  Predictive Intelligence flow). T-0294 now rebuilds the flows index first. Next free ticket: **T-0309**.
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
