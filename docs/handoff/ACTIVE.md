## Stan
Sesja directora z użytkownikiem 2026-12-23. Otwarte pytania rozstrzygnięte, tickety gotowe. Dalej ORCHESTRATOR według "Order now" w `docs/tickets/QUEUE.md`. Kodu w tej sesji nie zmieniano.

## Zrobione
- T-0867: użytkownik zagrał i zostawia styl D, ale chce poprawek (runda 2). Opis tylko w kopii ticketu w worktree `..\pax-game-screen-proto`: `## Context` "Round 2" oraz kroki 5-6. Decyzje 47-64 w `docs/plans/ui-refactor.md` na `main`.
- T-0872 (nowy): dymki uciekają od swojego przycisku, bo pozycja nie uwzględnia skali UI; opis żetonu na mapie zostaje po zjechaniu kursorem. Oba błędy sprawdzone w działającej grze.
- T-0836: odblokowany, ostatnią rundę buduje Opus.
- T-0854: odłożony, zestawy C1-C3 odrzucone, stare dźwięki zostają.

## Do zrobienia
1. Commit dokumentów directora na `main`, osobno od niezacommitowanego kodu T-0836.
2. Równolegle: T-0867 runda 2 (designer, w worktree), T-0836 (`builder` z modelem `claude-agent/opus#high`) i T-0872 (builder) na `main`.
3. Po commicie T-0872: `main` do `ui-refactor`, dopiero potem ostatnie zrzuty i ocena użytkownika.
4. Po "tak": krok 7 T-0867, pełne QA, recenzje, commit, merge, potem T-0866. Sprawdzić 2 czerwone pliki vitest `fxGeometryViews` i `fxSheetsViews` (designer: CRLF w `frontend/scripts/fx-sheets.mjs`, nie porównane z main).

## Decyzje
- Worktree: nie resetować, nie czyścić, nie robić stash, nie przełączać gałęzi. Kroki 1-4 T-0867 są tylko tam, niezacommitowane.
- Start gry z worktree: `node scripts/ui_refactor_dev.mjs <scena> --reset --port=<port>`; `action` :5283, `strategy` :5285, `battle` :5286.
- Kandydaci dźwięków w `assets/extra/sfx/ui_candidates/` (main i worktree) są tylko lokalne, nigdy do commita.
- T-0871: reset hasła na już zamkniętym stole zostawia miejsce w zapisie (znany limit); wymagany restart backendu.

## Otwarte pytania
- Czy `scripts/ui_refactor_dev.mjs` zostaje w repo (do rozstrzygnięcia przy merge T-0867).
- Dźwięki: kierunek do ustalenia z użytkownikiem później (T-0854).

## Pliki
- main, dokumenty: docs/tickets/{QUEUE,T-0836-frontend-account-and-table-plumbing,T-0854-ui-sounds-import-chosen,T-0872-popover-scale-and-stuck-map-info}.md, docs/plans/ui-refactor.md, docs/handoff/ACTIVE.md
- main, kod T-0836 (niezacommitowany): frontend/src/api/actorIdentity.ts (+test), frontend/src/domains/network/useBackendPush.ts (+test), frontend/src/domains/account/
- worktree, T-0867 (niezacommitowane): docs/tickets/T-0867-focus-surface-strategy-pick.md, frontend/src/**, scripts/ui_refactor_dev.mjs
