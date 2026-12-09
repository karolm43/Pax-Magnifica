# Handoff 2026-12-09 (audit fix batch)

> **Director 2026-12-09, later:** the audit fix batch is committed and green - see `# 0.` below. The trailer is
> committed (`f0ce2fc5`) and paused. Testing tools shipped (user decision 2026-12-09): card lab T-0281/T-0282,
> bug report -> regression case T-0283, text-vs-code review T-0284/T-0285 (T-0285 runs overnight with T-0257).

Other workstreams: PAX block (closed, committed) below; trailer block (second chat) - its files stay untouched.

# 0. Audit fix batch - committed; overnight fuzz next (2026-12-09)

## Stan
Batch T-0266..T-0287 is committed and green. Only the overnight run is left, orchestrator only: T-0257, then T-0285.

## Zrobione
- Harness `5a79f21d`; T-0266..T-0277 as 10 per-ticket commits + T-0279 gate `bbc4786f`.
- Then T-0284 `cfec80b8`, T-0281 `fe4a6616`, T-0273 `f93f0eda`, T-0283 `64a561e9`, T-0282 `87db9fa6`,
  T-0276 `c990b24f` (also lands T-0273's per-step commodity settle), T-0280 `871cd394`.
- QA: non-engine 9465 passed / 112 skipped, legal choices 56, ruff+mypy+tsc+eslint clean, vitest 2378 full
  (pre-T-0276; the T-0276 folders 702), e2e 11/12 (`network-game.e2e.ts:196` flaky, passes alone), seed 15 clean.

## Do zrobienia
- T-0257: corpus ONCE with nothing else on the CPU - `uv run python -m tests.engine.fuzz --corpus --jobs 8` -
  then greedy full games to 10 VP: PAX, 3/4p, rotation.
- T-0285 after it (both CPU-bound): review on DeepSeek from `fuzz_reports/text_vs_code/`; if missing, regenerate
  with `uv run python -m src.audit.text_vs_code --content all`.
- Restart the backend before manual testing: new routes `/lab`, `/bug-report`, the `phase_started` fact, auto advance.

## Decyzje
- Corpus runs once per batch, orchestrator only, never in parallel with other CPU work.
- T-0282 ships as is (user decision): the "Try it" button exists only on deck cards, and today's lab has only
  faction-component saves, so no button shows yet; faction chips have no button until the follow-up ticket.

## Otwarte pytania
- Director tickets needed: "Try it" on faction-component chips + deck-card `@covers` lab scenarios.
- Director ticket needed: `fuzz_mixed_seed16.json` stalls on a production step in round 8.
- Director ticket needed: `src/core/actor.py:481` stale blocking reason "speaker is advancing the next phase";
  the agenda coach-hint target is orphaned.
- R51/R46 do not state the 2026-12-09 commodity decision (rules-doc bug).
- `docs/PROGRESS.md` is 136 KB - archive the oldest blocks.
- Next free ticket: **T-0288** (highest present is T-0287).

## Pliki
Committed: `docs/tickets/T-0266..T-0287`, `docs/tickets/QUEUE.md`, `docs/PROGRESS.md` - per-file detail from
`git log --name-only` on those commits. Uncommitted and not this session's: `.opencode/agents/reviewer.md`,
`docs/tickets/{T-0285-…,T-0286-…}.md`, `QUEUE.md`, this file.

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
