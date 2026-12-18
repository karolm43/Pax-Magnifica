## Stan
Block closed 2026-12-18: T-0574 window re-sweep committed, gate row E RED 17; LORE-1 paused and FROZEN. Director (2026-12-18) ticketed ALL T-0574 findings + the 7 PAX stalls + follow-ups as block **10a** in `docs/tickets/QUEUE.md`: T-0707..T-0721 (run 3 = T-0721 last). Block 10a runs BEFORE T-0257. User decisions 2026-12-18: an unresolved primary blocks phase/round change; Crisis Pact Warfare makes its owner active (T-0717 records both). The handoff items below are covered by those tickets.

## Zrobione
- T-0703 c6ab33dc (UI scale + Settings slider), T-0704 61944de6 (sweeps 2560 first), T-0706 535981d0 (gentler auto scale: 2560x1440 ~1.083, 4K 1.25).
- T-0705 e3c6a7f7: designer look at 2560 (DS Range, bigger strategy cards, card-shaped action cards/notes, translucent Activity overlay not shifting the board, centred reveals, Council notice under the tab strip) — user accepted.
- T-0574 4abf8358: window re-sweep, `docs/audit/2026-12-15/WINDOWS_VERIFY.md`, Open findings 17, gate row E RED 17.

## Do zrobienia
- Director: ticket the T-0574 findings + unticketed builder follow-ups: fit-board / scroll-to-planet centre under the Activity glass (`PannableMapView.tsx:150-165`); width media queries see the real window when the UI scale slider >100% (top-bar counters clip, Warfare over strategy cards; t705 shot `2560-150-hud.jpg`); `state/activityRail.ts:6-7` comment cites the old 1.33 scale; `window_sheets.py` should skip PNGs older than the run (5 stale PAX 1.0 keys).
- Findings: high O1 battle column at 1366, O4 secondary window over top bar, O6 no window for a pending decision, S2 SCD buttons cut by planet card (17 total).
- 7 PAX fuzz stalls (seeds 2, 24, 37, 44, 58, 84, 87: Leadership distribute, Warfare primary, reaction windows; `fuzz_reports/pax/fuzz_*_seed*.json`).
- LORE-1 FROZEN: never stage/restore/edit `frontend/src/entities/lore/{cardLore,dsCardLore,paxLore}.ts` until the user says done; `relics.test.ts:66` fails meanwhile. After "done": lore QA (`lore_provenance.py`, tsc, eslint `src/entities/lore`, vitest `src/entities/lore`) and commit those 3 files. T-0694/T-0695 wait for the user.
- T-0257 overnight fuzz runs alone on the CPU.

## Decyzje
- Auto UI scale: 2560x1440 ~1.083, 4K 1.25; T-0705 look accepted by user — do not revert.
- The 3 lore files are the user's hand-mix of old (aee3fa56^) vs new (HEAD) entries; treat as user-owned, not repo state.

## Otwarte pytania
- Parallel session's portraits/bentor notes were NOT in ACTIVE.md when this brief was written (file held only the LORE/T-0574 text), so nothing was preserved; tree has uncommitted `frontend/src/pages/home/portraitFraming.ts`, `frontend/public/faction_portraits/bentor.png` and untracked `bentor2.png` — not ours, do not stage.

## Pliki
docs/handoff/ACTIVE.md, docs/audit/2026-12-15/WINDOWS_VERIFY.md, docs/audit/gate_manual.json; frontend/src/entities/lore/cardLore.ts, dsCardLore.ts, paxLore.ts (FROZEN, user-owned); frontend/src/pages/home/portraitFraming.ts, frontend/public/faction_portraits/bentor.png, bentor2.png (parallel session)
