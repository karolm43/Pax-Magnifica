## Stan
`main` ma T-0873, T-0837, T-0839, T-0842 i decyzję planu 69. Aktywny T-0867 w worktree `..\pax-game-screen-proto`: trwa runda 1 poprawek u designera, wszystko niezacommitowane.

## Zrobione
- `main`: T-0873 (`fbd31193`), T-0837 (`7db6a45c`), T-0839 (`c2de4245`), T-0842 (`4a5128ff`), decyzja 69 (`3f5f5dc7`) w `docs/plans/ui-refactor.md`; PROGRESS i QUEUE aktualne.
- Worktree `ui-refactor` @ `bfdd7f86`: T-0867 (~102 niezacommitowane pliki), użytkownik zaakceptował wygląd. Recenzja runda 1 (Muse Ember) CHANGES_REQUESTED; lista `### Rework round 1` w kopii ticketu w worktree, wynik ma trafić jako `### Rework round 1` w Result.

## Do zrobienia
1. Designer `ses_d5dee824fffebzt4jexZIB34PN` (`claude-agent/opus#high`) kończy rundę 1: zoom na telefonie, lista otwartych gier na desktopie, prawdziwe powody zablokowanych przycisków koła, reset odbiorcy Checks and Balances, zoom od Fit, wyścig pełnego logu, limit skali UI w małym oknie (decyzja 69), drobne.
2. Po raporcie QA orchestratora w worktree: tsc, eslint src e2e, vitest src, build; Playwright po jednym specu na `E2E_BACKEND_PORT=8135` / `E2E_FRONTEND_PORT=5335`; otworzyć zrzuty `fuzz_reports/ui-refactor/t0867/round4`.
3. Re-recenzje: reviewer `ses_d5ccecc1dffepqggEqkugLtLZN`, ponytail-reviewer `ses_d5cceb5e5ffew2q8kh9bE5rNN3` (oba `opencode-go/muse-ember-1.1#high`). Potem commit jawnych plików w worktree bez `scripts/ui_refactor_dev.mjs`, merge do `main` (ponownie sprawdzić brak nakładających się plików), QA na `main`, PROGRESS, QUEUE.
4. Modele: builderzy `claude-agent/opus#medium`, recenzenci `opencode-go/muse-ember-1.1#high`, designer `claude-agent/opus#high`; podawać `model` w każdym wywołaniu (pliki agentów mają stare, `.opencode/**` edytuje użytkownik).
5. Po merge T-0867: T-0874, T-0840, T-0841; designer: T-0866, T-0838, T-0843.

## Decyzje
- Nie ruszać: worktree nigdy nie resetować, czyścić, stashować ani przełączać gałęzi (~102 pliki niezacommitowane); sceny deweloperskie użytkownika na 5283/5285 (backendy 8110/8112) muszą zostać uruchomione.

## Otwarte pytania
- Czeka na użytkownika: restart backendu po T-0837; hosting z prawdziwym Tailscale i telefonem (T-0842 krok 5); nocny bot T-0830 potrzebuje świeżego „tak”.
- Dla directora: host trzyma dwa miejsca przy publicznym stole (blokuje T-0844); Leave widza otwiera listę LAN; serwer online może odpowiadać na LAN discovery (`src/api/__main__.py:251`, tylko z kodu); `/game/new` bez strażnika rozpoczętej gry; wymagane oferty mogą czekać za opcjonalnymi.
- Znane: vitest `fxGeometryViews` i `fxSheetsViews` nie ładują się tylko przez CRLF w tym worktree; przed reworkiem przeszło 4044 innych testów.

## Pliki
- main: docs/tickets/QUEUE.md, docs/PROGRESS.md, docs/plans/ui-refactor.md, docs/handoff/ACTIVE.md
- worktree (`C:\Users\Karol\Desktop\pax-game-screen-proto`, niezacommitowane): docs/tickets/T-0867-focus-surface-strategy-pick.md, docs/UI_DECISIONS.md, frontend/src/**, frontend/e2e/**
