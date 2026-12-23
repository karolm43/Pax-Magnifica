## Stan
T-0867 (game screen, style D) is merged to `main` (`b413e0b1`). The user talked with the director on 2026-12-23: decisions 72-94 in `docs/plans/ui-refactor.md`, new tickets T-0875..T-0882. **The queue starts when the user tells the orchestrator "start from T-0879".** Order: "Next block" in `docs/tickets/QUEUE.md`. The tickets, the plan, the queue and this file are not committed yet: commit them first.

## Zrobione
- `main`: T-0867 + wcześniejsze T-0873, T-0872, T-0837, T-0839, T-0842; decyzje 69-71 w `docs/plans/ui-refactor.md`; `docs/tickets/QUEUE.md` ma sekcję „Paused by the user”.
- QA na `main`: tsc, eslint, build czyste; vitest 521 plików / 4243 testy; Playwright `network-game`, `solo-game`, `board-rotation`, `tactical-flow`, `milty-draft`, `opening` zielone.
- Nie zrobione: wizualne bazki (`npm run e2e:visual`) niezatwierdzone ponownie po nowym ekranie; audyty window / shell / monkey.

## Do zrobienia
1. **T-0879 first** (builder): "Fly" loses the picked ships in the user's current game. Workaround until then: "Add" beside the system on the map, then "Fly". T-0874 may run beside it. Then T-0875 and T-0881, then T-0876 alone.
2. Designer after T-0876: T-0877, T-0866, T-0878, T-0880, T-0882, T-0838, each judged by the user in the running game before tests and reviews. Builder after T-0876: T-0840, T-0841. Then T-0843, T-0844. Pass `model` in every worker call (builder `claude-agent/opus#medium`, designer `claude-agent/opus#high`, both reviews `opencode-go/muse-ember-1.1#high`); `.opencode/**` is edited by the user.
3. Czeka na użytkownika: restart przez `start.cmd` (nowy ekran + backend T-0837); hosting z prawdziwym Tailscale i telefonem (T-0842 krok 5, `bash scripts/setup_online_wizard.sh`), niepilne; nocny bieg bota T-0830 potrzebuje świeżego „tak”.

## Decyzje
- The end-of-turn effects keep opening by themselves after the action (T-0863 stays); T-0881 only explains the transition and changes the texts.
- The user's live game runs on :8000 / :5173 from `saves/game-20261223-161055.db`: do not touch it, tell the user when a restart is needed.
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
