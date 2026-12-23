## Stan
T-0867 (ekran gry w stylu D) zaakceptowany przez użytkownika, na `ui-refactor` (`9ea19eb6`) i zmergowany do `main` (`b413e0b1`). **Kolejka wstrzymana przez użytkownika (2026-12-23)**: najpierw rozmowa z designerem, żaden ticket nie startuje bez „tak” użytkownika.

## Zrobione
- `main`: T-0867 + wcześniejsze T-0873, T-0872, T-0837, T-0839, T-0842; decyzje 69-71 w `docs/plans/ui-refactor.md`; `docs/tickets/QUEUE.md` ma sekcję „Paused by the user”.
- QA na `main`: tsc, eslint, build czyste; vitest 521 plików / 4243 testy; Playwright `network-game`, `solo-game`, `board-rotation`, `tactical-flow` zielone. Teraz orchestrator puszcza `milty-draft` i `opening` — wynik: jego ostatnia wiadomość albo `docs/PROGRESS.md`.
- Nie zrobione: wizualne bazki (`npm run e2e:visual`) niezatwierdzone ponownie po nowym ekranie; audyty window / shell / monkey.

## Do zrobienia
1. **Rozmowa z designerem** (użytkownik): nowa sesja startująca z tego pliku + ticketu, nie stara sesja designera (długa, droga). Otwarte ticket designer: T-0866 (okno transakcji: partner z kart portretów, tabela give / get; użytkownik ocenia w działającej grze przed testami i recenzjami), T-0838 (wygląd login / invite / lobby i panel admina; działa, wygląda surowo; `frontend/src/pages/{LoginPage,InvitePage,LobbyPage}.tsx`, `frontend/src/domains/account/`), T-0843 (landing). Zaakceptowany styl: `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md`, `docs/plans/ui-refactor.md` (decyzje 1-71). Nowe życzenia -> director jako tickety albo numerowane decyzje planu. 5 „Left as nits” z końca T-0867 może wejść do ticketu designera.
2. **Orchestrator po pauzie** (`docs/tickets/QUEUE.md`): T-0874 i T-0840 (builder, `claude-agent/opus#medium`), T-0866 (designer, `claude-agent/opus#high`), potem T-0841, T-0838, T-0843, T-0844. Obie recenzje na `opencode-go/muse-ember-1.1#high`; `model` podawać w każdym wywołaniu, bo `.opencode/**` edytuje użytkownik.
3. Czeka na użytkownika: restart przez `start.cmd` (nowy ekran + backend T-0837); hosting z prawdziwym Tailscale i telefonem (T-0842 krok 5, `bash scripts/setup_online_wizard.sh`), niepilne; nocny bieg bota T-0830 potrzebuje świeżego „tak”.

## Decyzje
- Kolejka stoi do słowa użytkownika po rozmowie z designerem (`docs/tickets/QUEUE.md:96`).
- Worktree `C:\Users\Karol\Desktop\pax-game-screen-proto` zcommitowany poza `scripts/ui_refactor_dev.mjs` (celowo niezacommitowany): nie resetować, nie stashować, nie zamykać scen. Sceny działają z niego (pokazują gałąź, nie `main`): 5283 (action) i 5285 (strategy) otwarte przez użytkownika; 5284, 5288, 5289, 5291 z rund designera — pytać użytkownika przed zamknięciem.
- Designera prowadzi nowa sesja, nie stara.

## Otwarte pytania
- Dla directora: host trzyma dwa miejsca przy publicznym stole (blokuje T-0844); Leave widza otwiera listę LAN; serwer online może odpowiadać na LAN discovery (`src/api/__main__.py:251`, tylko z kodu); `/game/new` bez strażnika rozpoczętej gry; wymagane oferty mogą czekać za opcjonalnymi („+3 more”) — `docs/tickets/QUEUE.md` Backlog.
- ⚠️ ASSUMPTION: kolejność po pauzie (T-0841 przed T-0838) wg zlecenia; `QUEUE.md` wymienia T-0841 tylko w liście buildera — uzgodnić przy wznowieniu.

## Pliki
docs/handoff/ACTIVE.md
docs/tickets/QUEUE.md
docs/plans/ui-refactor.md
docs/tickets/T-0867-focus-surface-strategy-pick.md
(worktree `pax-game-screen-proto`: `scripts/ui_refactor_dev.mjs` niezacommitowany)
