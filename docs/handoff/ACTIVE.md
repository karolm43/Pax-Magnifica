## Stan
Blok 72 + T-0417..T-0419, T-0294, T-0344 domknięte/commitnięte (HEAD `71f34d3a`). RUNNING NOW: T-0345 krok 1 — `npm run e2e:playtest`, 4 gry (official-6p/4p, pax-6p/3p, ≤90 min/gra), CPU alone.
## Zrobione
- Blok 72 T-0407..T-0416 (PAX xfail fixes + decyzje usera; `7556719a`…`467ef486`; PROGRESS `31fedc8d`).
- T-0418 `62115cf8`, T-0419 `b8e4ce8f`, T-0417 `669fee40`: stale-todo guard, 28 stale todos usuniętych; non-engine 10698 passed, ruff+mypy clean.
- T-0294 `3825570b`: window sweep 534/534; Ember 53 findings / Opus zweryfikował 50 real; `docs/audit/2026-12-09/WINDOWS_REVIEW.md`; gate row E RED (22 open).
- T-0344 `71f34d3a`: harness smoke 118 shots, 5.3 min, exit 0; 63× 422 console errors.
## Do zrobienia
- T-0345 krok 1 trwa w tle; smoke: `fuzz_reports/playtest/official-4p_smoke_2026-12-12/`. Jeśli sesja padła: sprawdź `fuzz_reports/playtest/<game>/` (shots/`STALL.json`), dograj brakujące z `PLAYTEST_GAMES`, potem `uv run python scripts/playtest_sheets.py`.
- T-0345 kroki 2-5: batche Ember ~15 sheets; 1× Opus explore/gra (weryfikacja + 10% clean sample); `REPORT.md` w `docs/audit/playtest_2026-12-11/`; `gate_manual.json` klucz `playtest_agent`; gate `--write`.
- Potem T-0257 (fuzz corpus + greedy do 10 VP) LAST. Dyrektor ticketuje 22 findingi T-0294 + findingi T-0345; powtarzać, aż gate rows A-E + `playtest_agent` = 0.
## Decyzje
- Routing: builder/scribe/explore = Muse Ember; reviewer = SubQ Savant; screenshot verification = Opus (`claude-agent/opus#high` przez explore).
- Orchestrator nie pisze w `tests/` ani `docs/audit/` (permission) — delegować do builder/scribe; hunki `tests/pax_rulings_status.json` stage'owane per ticket przez `git apply --cached`.
- Restart backendu przed ręczną grą (zmiany queued plays / pause chain / legal enumeration).
## Otwarte pytania
- Follow-upy dyrektora (wszystkie w `docs/tickets/QUEUE.md`): Executive Order + PAX unable pass zostawia reveal window otwarte; R51 nie mówi „unable pass closes the window”; stale comment `agenda_phase.py:1141`; `agenda.cannot_vote` koliduje z hook point; `battle_units._rolls_twice` HOOK-CANDIDATE; `C_leaders.md:120-121` restates dannel/7.
- Z T-0294: Diplomacy `ready_planets` pokazuje listę planet-cards vs reguła „planets only on the map” — decyzja dyrektora/usera blokuje.
## Pliki
docs/handoff/ACTIVE.md
docs/PROGRESS.md
docs/tickets/QUEUE.md
docs/audit/GATE.md
docs/audit/2026-12-09/WINDOWS_REVIEW.md
fuzz_reports/playtest/official-4p_smoke_2026-12-12/
