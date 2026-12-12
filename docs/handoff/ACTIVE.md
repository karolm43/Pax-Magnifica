## Stan
HEAD `23b398c7`. T-0345 STOPPED decyzją usera 2026-12-12 ~15:20, niedokończony, status open. W drzewie untracked bilety dyrektora T-0420..T-0444 + modified `docs/tickets/QUEUE.md` — równoległa sesja dyrektora, orchestrator ich nie commitował.
## Zrobione
- T-0344 `71f34d3a`: harness smoke 118 shots, 5.3 min, exit 0; 63× 422 console errors.
- T-0294 `3825570b`: window sweep 534/534; 22 open findings, gate row E RED; dyrektor napisał fixy T-0420..T-0444 (niecommitnięte).
- Blok 72 T-0407..T-0416 oraz T-0417 `669fee40`, T-0418 `62115cf8`, T-0419 `b8e4ce8f` domknięte wcześniej.
- T-0345 częściowo (`npm run e2e:playtest`): official-6p 1241 shots, winner p6, runda 9, 57 min, no stall; official-4p 1204 shots, winner p2, runda 9, 54 min, no stall; pax-6p 1476 shots, runda 8+, skończony 90-min budget, brak `STALL.json`; pax-3p ~644 shots, ubity w rundzie 7.
## Do zrobienia
- Dyrektor ticketuje fix: harness `frontend/e2e/audit/playtest.playtest.ts` i/lub logika opuszczania setup screena + błędy 422 w konsoli.
- Potem rerun T-0345 (wszystkie 4 gry albo min. official-4p i pax-3p), sheets, batche Ember ~15 sheets, weryfikacja Opus per gra, `REPORT.md` w `docs/audit/playtest_2026-12-11/`, `gate_manual.json` klucz `playtest_agent`, gate `--write`.
- Na końcu T-0257 LAST; dyrektor ticketuje findingi T-0294/T-0345 do gate 0.
## Decyzje
- Routing: builder/scribe/explore = Muse Ember; reviewer = SubQ Savant; screenshot verification = Opus (`claude-agent/opus#high` przez explore).
- Orchestrator nie pisze w `tests/` ani `docs/audit/` (permission) — delegować builder/scribe; `tests/pax_rulings_status.json` per ticket przez `git apply --cached`.
- Restart backendu przed ręczną grą (queued plays / pause chain / legal enumeration).
## Otwarte pytania
- BLOCKER visual review T-0345: official-4p (603 identyczne klatki `000005..001265`) i pax-3p (268 `000007..000619`) — viewer zostaje na setup screen "Public objectives / Begin the Strategy Phase", silnik gra dalej; screenshoty bezużyteczne. Przyczyna nieznana: harness nie klika "Begin..." dla viewera ALBO UI nie opuszcza setup screena, gdy serwer jest już za setupem (człowiek klika ręcznie, więc może harness-only). official-6p/pax-6p wyglądają normalnie.
- Console: wielokrotne "Failed to load resource: 422 (Unprocessable Content)" (smoke 63/118 shots), 1× 404 — przyczyna nieznana. Sheets dla full run niezbudowane; review Ember/Opus nie rozpoczęty.
- Follow-upy dyrektora w `docs/tickets/QUEUE.md`: Executive Order + PAX unable pass zostawia reveal window otwarte; R51 brak „unable pass closes the window”; stale comment `agenda_phase.py:1141`; `agenda.cannot_vote` koliduje z hook point; `battle_units._rolls_twice` HOOK-CANDIDATE; `C_leaders.md:120-121` restates dannel/7. Diplomacy `ready_planets` lista planet-cards vs „planets only on the map” — decyzja dyrektora/usera blokuje (też T-0442).
## Pliki
docs/handoff/ACTIVE.md
docs/tickets/QUEUE.md
docs/tickets/T-0420..T-0444-*.md
frontend/e2e/audit/playtest.playtest.ts
fuzz_reports/playtest/<game>/ + docs/audit/playtest_2026-12-11/
