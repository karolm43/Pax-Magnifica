# Handoff 2026-12-09 (after the night audit)

Three workstreams. **0. Night audit + cleanup - done and committed (2026-12-09); next session starts at its
"Fix plan".** 1. PAX block - closed and committed. 2. Trailer block (second chat) - its files stay untouched.

# 0. Night audit + component cleanup - start here

Committed 2026-12-09 (5 code commits + 1 docs commit). T-0252..T-0263 are `done` except T-0257 (`blocked`, waits
for the user). Read in this order: this section, `docs/audit/2026-12-09/SUMMARY.md` (matrix + top 15), then only
the report a fix ticket needs. Do not re-read the night chat.

## Tickets and state

| Ticket | What | Status |
|---|---|---|
| T-0252 | fuzz harness `--dump-windows` / `--deal-rotation`, official run, `FUZZ_OFFICIAL.md` | review |
| T-0253 | PAX fuzz run, `FUZZ_PAX.md` | review |
| T-0254 | `src/audit/compliance_sweep.py`, `COMPLIANCE_*.md` | review |
| T-0255 | `src/audit/action_card_windows.py`, `ACTION_CARD_WINDOWS.md` | review |
| T-0256 | `npm run e2e:windows` screenshot sweep, gallery, `WINDOWS.md` (final re-run cut by user) | review |
| T-0257 | greedy full games - 6 official 6p games finished, rest cut by user | blocked |
| T-0258 | flow scenarios dump windows (`CUSTODIAN_DUMP_WINDOWS`), `FLOW_WINDOWS.md` | review |
| T-0259 | `SUMMARY.md` | review |
| T-0260 | `assets/excluded_components.json` + catalog filter (user exclusions) | review |
| T-0261 | compliance audit counts only what factions/decks use | review |
| T-0262 | Ghemina homebrew source fix; Keleres I.I.H.Q. already replaced by TE breakthrough | review |
| T-0263 | `scripts/window_sheets.py` - 26 contact sheets for a cheap visual review | review |

QA at close (orchestrator, 2026-12-09): `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 9366
passed, 112 skipped; `uv run ruff check src tests` clean. Every ticket's own QA was run by the orchestrator except
the 5-11 min fuzz tests (run by the builders). **Restart the server** before manual play (T-0260 changes the catalog).

## Commits (done 2026-12-09)

Fuzz + flow window dumps (T-0252/53/58), compliance sweep (T-0254/61), action-card windows (T-0255), screenshot
sweep + sheets (T-0256/63), exclusions + Ghemina source (T-0260/62 in one commit - shared `registry.py`), then the
docs. Trailer files and the trailer `orchestrator.md` permission hunk were left for the trailer chat.

## What the audit verified, and what it did not

| Area | Covered | Result |
|---|---|---|
| Components (official 899 rows, PAX 916) | every catalog entry, static | after cleanup: official **0 broken**; PAX **3**: Xxcha agent Ggrocuto Rinn (no channel), Fires of the Gashlai and Gift of Prescience (hand window never opens) - verify on a live PAX game, may be audit false positives. ~18 % work but have no flow scenario test (list in `COMPLIANCE_*.md` "Untested"). |
| Action cards (142 per set) | every card classified from engine facts | 0 unreachable. Slip (can be lost to a fast opponent): `abs`, `stability`. HOLD-only and blocked by a die roll: `bunker`, `emergency`, `f_prototype`, `fire_team`, `ghost_squad`, `mb1-4`, `parley`, `reveal_prototype`, `s_retreat1-4`, `waylay`. Scramble's AFB branch has no pause at all. |
| Random games | 80 official + 96 PAX, every faction, every action card and relic dealt | 90 % clean; ~65 % of implemented effects fired at least once (never-fired lists in `FUZZ_*.md`). |
| Decision windows | 104 kinds, 464 saves, opened in the real UI at 1920 and 1366 | all load, no JS errors; unreached: `pendingOffers=deal`, `pendingOffers=pools`. |
| Full games to 10 VP | 6 official 6-player greedy games | all finished with a winner; PAX, 3/4 players and faction rotation **not run** (~48 min per 6p game). |
| Not covered | exact rule correctness in edge cases (user's rulings audit, other chat), two humans over the network, non-decision screens (menu, lobby, setup), taste (needs the visual review below) | - |

Cleanup done (user decision 2026-12-09, in `assets/excluded_components.json`): Galactic Events (separate mode),
F.S.S. Orlando, Nekro c4r/c4y techs (other mode), old Naalu mech/Omega/agent (Naalu uses the TE versions), generic
Keleres Rider, I.I.H.Q. as a technology (TE breakthrough `keleresbt` replaces it). Void Tether is the token of the
Empyrean breakthrough and works. Ghemina (Discordant Stars) no longer leaks into official.

## Fix plan, in order (one ticket each; `rulings` agent first for every rules ticket)

1. **Stalls** (a game cannot continue) - each has a `--replay-file` command in `FUZZ_*.md`:
   a. granted Sustain Damage: hit planner ignores it, `COMBAT_ASSIGN_HITS` deadlock, 6/80 official games
      (`src/engine/legal_tactical.py:179` vs `src/core/battle_units.py:632`; also Space Cannon). Check whether a
      human hits the same wall in the UI (`battle.py:1863` "Cover exactly N hits") - likely yes.
   b. Rearmament Agreement mandatory offer vs Naaz-Rokha Eidolon Maximum: cannot accept, cannot decline.
   c. Elimination leaves `active_player_id` / windows on the removed player (`src/core/elimination.py:245-284`).
   d. PAX agenda COUNTED: speaker's `agenda_confirm` rejected "not enough command tokens" while holding 6.
   e. PAX strategy pick: one card left unpicked, no candidate - first decide engine bug vs bot generator.
2. **Illegal state**: PAX commodities above the commodity value after it drops (3 games); 2 command tokens vanish
   (1 game); mandatory offers are never re-checked at answer time (`triggers.py:787`, `:819-829`).
3. **Windows** (design tickets, Opus `designer`, one window each): the collapsed "Decisions" pill covers the
   reaction/Sabotage banner buttons at 1366 (7 screens); Imperial Arbiter window 149 px below a 1366x768 screen;
   technology names clipped in the research overlay; strategy-primary dialog without accessible name (136 screens);
   reaction/Sabotage banners with no visible title; text under 12 px almost everywhere (design-system font scale -
   one decision, not per window).
4. **Action-card decision with the user**: "Wait!" button for everyone vs more protective pauses
   (`ACTION_CARD_WINDOWS.md`); the slips and the die-roll-blocked list above are the input.
5. **PAX verify**: Ggrocuto Rinn, Fires of the Gashlai, Gift of Prescience on a live PAX game.
6. **Visual review** (orchestrator, Opus, a fresh session, ask `/usage` first; skip above ~60 %): look at
   `fuzz_reports/windows/sheets/sheet_01..26.png` (one crop per window kind, index in `sheets/index.md`); the
   action-card windows (reaction pause, Sabotage/held play) are on sheets 05-10 and 16-24. Write design tickets
   from what is ugly or confusing.
7. **T-0257**: user decision 2026-12-09 - re-run the sized greedy command from `GREEDY_GAMES.md` overnight on
   DeepSeek, after the fixes of points 1-2 are committed.
9. **User reports 2026-12-09**: Thunder's Edge expeditions can be done at any moment of the turn (user: should be
   at the end); the hand bar is not shown during combat (user wants it). Both get tickets after `rulings`/`explore`.
8. Small: one flows save references `absol_dynamiscore` (Absol source not enabled, load 422) - find which flow
   scenario uses it; frontend `units.ts` mirror still says `base` for Ghemina units.

## Do not test the same thing twice

The night left tools, not just reports. A later session re-runs only what its change touches:

| Changed | Re-run | Time |
|---|---|---|
| any component, hook, effect input | `uv run python -m src.audit.compliance_sweep --write`; `uv run python -m src.audit.action_card_windows --write` if timing/reactions changed | 1-2 min |
| a stall/invariant fix | only its `--replay-file fuzz_reports/<content>/fuzz_*.json` command from `FUZZ_*.md`, then `uv run python -m tests.engine.fuzz --corpus` (all recorded seeds) | minutes |
| a decision window (frontend) | `npm run e2e:windows` with `AUDIT_ONLY=<key>` for the touched keys, then `uv run python scripts/window_sheets.py` | seconds-minutes |
| a flow scenario / new interactive card | `CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows uv run pytest -q -n 4 tests/factions` + `uv run python -m tests.window_dump` | ~3 min |
| before a release only | the full night plan (`docs/handoff/NIGHT_AUDIT.md`) | night |

Baselines to compare against: `docs/audit/2026-12-09/*.md` (counts), `fuzz_reports/windows/*/index.json` (window
kinds reached), `tests/engine/fuzz_seeds.json` (every failing seed is now a regression seed). `fuzz_reports/` is
git-ignored: if it is lost, re-create it with the commands above; the reports in `docs/audit/` stay.
A fixed finding is closed by its replay turning green and the regenerated report count dropping - never by
re-running the whole audit.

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
