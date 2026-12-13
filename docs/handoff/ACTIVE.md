## Stan
HEAD `a23aac59`; niezacommitowane przy pisaniu: sekcja block 75 w `docs/PROGRESS.md` + ten plik. Block 75 domknięty: T-0446..T-0458 i T-0460..T-0465 scommitowane (`d0b941d5..HEAD`). Gate `3605de92`: A 0, B official untested 20 / PAX 10 (głównie objectives bez sekcji rulingów — bilety na testy pisze dyrektor), C 0, D/E stale. T-0459 IN PROGRESS: krok 1 i 2 gotowe, został krok 3.

## Zrobione
- T-0446..T-0458, T-0460..T-0465: commity `d0b941d5..HEAD` (m.in. T-0455 heavy command-token board state, ostatni commit); gate `3605de92` w `docs/audit/GATE.md`.
- T-0459 krok 1: stare shots/sheets przeniesione do `fuzz_reports/windows/shots_2026-12-13-pre` i `sheets_2026-12-13-pre`.
- T-0459 krok 2: rebuild flows index (`CUSTODIAN_DUMP_WINDOWS` + `python -m tests.window_dump fuzz_reports/windows`); klucz heavy-tokens zweryfikowany w `fuzz_reports/windows/flows/index.json:3548`.

## Do zrobienia
- T-0459 krok 3: `cd frontend && npm run e2e:windows` (~1 h, sam na CPU) + `scripts/window_sheets.py`, eye review (Ember czyta wszystkie sheets, jeden Opus explore weryfikuje), `WINDOWS_VERIFY.md`, `gate_manual.json`, `gate --write`.
- Potem lobby block T-0466..T-0476, dalej T-0345, na końcu T-0257 (kolejność niżej).
- Restart backendu przed ręczną grą: T-0447, T-0448, T-0449, T-0461 (nowe pole `AgendaPhaseState`), T-0463 (`web-data homePosition`).

## Decyzje
- Kolejność (user 2026-12-13, zapisana w `docs/tickets/QUEUE.md`): T-0459 -> lobby T-0466..T-0476 -> T-0345 -> T-0257.
- T-0472 (home page, designer) wstrzymany: Opus na limicie; user chce WYPRÓBOWAĆ Muse Ember (`opencode-go/muse-ember-1.1-free#high`) jako designera lobby UI (parametr `model` przy wywołaniu subagenta designer) — najpierw jeden mały ticket, porównanie jakości.
- Edycje biletów/QUEUE tylko przez Python `encoding="utf-8"` bez BOM.

## Otwarte pytania
- Follow-upy dyrektora jako noty orchestratora w `docs/tickets/QUEUE.md`: T-0447 invariant `suspended_window`; T-0449 held-play 422; T-0464 Munitions-only COMBAT_ROUND/START + Doctor Carrina untested + asymetria offer/queue R54; T-0452 guard tylko literalne `pax=True`; T-0457 pill BattleOverlay na miejscu tray; T-0462 restore focus PromptDock.

## Pliki
- docs/handoff/ACTIVE.md, docs/PROGRESS.md, docs/tickets/QUEUE.md, docs/audit/GATE.md
- docs/tickets/T-0446..T-0465-*.md (bez T-0459 w toku)
- fuzz_reports/windows/flows/index.json, fuzz_reports/windows/{shots,sheets}_2026-12-13-pre
