# Handoff 2026-12-08 (evening)

Two workstreams. The PAX block is closed and committed; the trailer block (second chat) is paused and holds the
only uncommitted files.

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
