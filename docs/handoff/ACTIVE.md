## Stan
Blok orchestratora 2026-12-22 wieczorem. T-0871 domknięte; gałąź `ui-refactor` (53ed6c02) stoi w worktree `..\pax-game-screen-proto` z niezacommitowanymi krokami 1-4 T-0867. Dalej DIRECTOR z użytkownikiem, który zdecyduje otwarte pytania.

## Zrobione
- T-0871 (4e365dd1, PROGRESS de406121): wygasłe widoki zwalniają miejsce, usunięte/zablokowane konta wypadają przy otwarciu zapisu, zamknięcie stołu i rozłączenie się wykluczają. Obie recenzje APPROVE, 629 testów celowanych, ruff i mypy zielone; pełnego backendu nie uruchomiono.
- T-0867 (ekran gry w stylu D): kroki 1-4 zbudowane, NIEOCENIONE przez użytkownika, cały kod NIEZACOMMITOWANY w worktree; status `review` w kopii ticketu w worktree. Dwa serwery zostawione: http://127.0.0.1:5283/game (własna tura) i http://127.0.0.1:5285/game (wybór strategii).

## Do zrobienia
1. Użytkownik ocenia T-0867: tak / nie. Worktree: nie resetować, nie czyścić, nie przełączać gałęzi. Zrzuty: `fuzz_reports/ui-refactor/t0867/` w worktree (część `after-*-2560x1440` starsza niż finalny kod: dock bez tła, "?" w feedzie; żywa gra jest aktualna). Restart z worktree: `node scripts/ui_refactor_dev.mjs action --reset --port=5283` i `node scripts/ui_refactor_dev.mjs strategy --reset --port=5285`.
2. Po "tak" (orchestrator): krok 5 T-0867 (testy `GameScreen/`, selektory E2E, cele samouczka, STYLE.md, UI_DECISIONS.md), pełne QA, obie recenzje, commit, merge. Sprawdzić 2 czerwone pliki vitest `fxGeometryViews` i `fxSheetsViews` (designer: CRLF w `frontend/scripts/fx-sheets.mjs`, nie porównane z main). Po "nie": nowa runda designera (nie liczy się jako rework).
3. DIRECTOR z użytkownikiem: pytanie do T-0836 (`## Question` w tickecie, opcje A / B / C); orchestrator poleca A: jedna runda ograniczona do trzech punktów, buduje `opencode-go/deepseek-v4.1-flash#max`, recenzuje Muse Ember.
4. Użytkownik wybiera dźwięki na `/dev/sounds` — T-0854 czeka.

## Decyzje
- T-0836: nie commitować kodu jak jest — dołączenie do stołu nie działa, gdy serwer odpowiada z normalnym opóźnieniem (testy tego nie łapią); blokuje T-0837, T-0839, T-0841, T-0842.
- T-0871: konta sprawdzane przy otwieraniu zapisu, nie przez przepisywanie zamkniętych zapisów; nieczytelna lub pusta baza kont zostawia wszystkich.
- T-0836: zamknięcie WebSocket 4404 używa wolnego ponawiania 10-60 s zamiast zatrzymania.
- T-0871: znany limit — reset hasła na już zamkniętym stole zostawia miejsce w zapisie; wymagany restart backendu. Do rozstrzygnięcia: czy `scripts/ui_refactor_dev.mjs` zostaje w repo; uwaga: przy 1366x768 menu dwóch kart strategii zasłania ikonę własnego przycisku.

## Otwarte pytania
- T-0867: czy użytkownik akceptuje ekran gry w stylu D (tak / nie) — blokuje krok 5 i merge, a za nim T-0840.
- T-0836: wybór A / B / C — blokuje T-0837, T-0839, T-0841, T-0842. ⚠️ ASSUMPTION: rekomendacja A jest orchestratora, nie decyzja użytkownika.
- T-0854: wybór dźwięków przez użytkownika.

## Pliki
- T-0871: src/api/{accounts,app,connection_manager,seats,tables}.py; src/api/routers/tables.py; tests/test_tables_api.py; docs/tickets/{T-0871-lobby-leftovers,QUEUE}.md
- T-0836 (main, niezacommitowane): frontend/src/api/actorIdentity.ts (+test); frontend/src/domains/network/useBackendPush.ts (+test); frontend/src/domains/account/ (nowe)
- T-0867 (worktree `ui-refactor`, niezacommitowane): docs/tickets/T-0867-focus-surface-strategy-pick.md; frontend/src/domains/game-shell/components/{ActivityPanel,BottomHandDock,FloatingMapToolbar,TabsControls,TacticalActionWindow,TurnControls}/**; fuzz_reports/ui-refactor/t0867/**
- docs/PROGRESS.md; docs/handoff/ACTIVE.md
