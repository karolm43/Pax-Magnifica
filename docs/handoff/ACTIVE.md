## Stan
Blok orchestratora 2026-12-22 zakończony, drzewo czyste: T-0835, T-0863, T-0864, T-0869, T-0870 zacommitowane. Dalej sesja DIRECTOR z użytkownikiem (panel transakcji + przepisanie T-0866/T-0867/T-0868); orchestrator może równolegle ruszyć T-0871 i T-0836.

## Zrobione
- T-0863 end-of-turn window: zamknięte (check w `docs/tickets/QUEUE.md`).
- T-0864 trades logic (d7bad34f): obie kolumny edytowalne, notatki-życzenia, obietnice jako debt tokens, Ready powiązane z transakcją; schemat zapisu 4.
- T-0870 sound sets (2ce9b976): trzy zestawy dźwięków, przełączane na żywo w `/dev/sounds`, fail-closed bramka licencji.
- T-0869 style D zaakceptowany (a315f72d na `prototype/art-direction`, worktree `..\pax-game-screen-proto`, `node frontend/src/prototype/artDirection/run.mjs action`, port 5398, serwer zatrzymany).
- T-0835 lobby API (1fab0bea): tabele create/list/join/leave/close, zaproszenia prywatne, przekazanie hosta, czat lobby, lista online; schemat zapisu 4.

## Do zrobienia
1. DIRECTOR z użytkownikiem: zaplanować panel transakcji i przepisać T-0866 / T-0867 / T-0868 (HOLD) wg decyzji 20-37 z `docs/plans/ui-refactor.md`; proponowana kolejność: ekran główny z top barem, wachlarz strategii, transakcja, potem pełne widoki, okna decyzji, walka.
2. Użytkownik wybiera dźwięki na http://localhost:5173/dev/sounds (`start.cmd`), "Copy my choice", potem T-0854.
3. Orchestrator bez directora: T-0871 (backend) i T-0836 (frontend plumbing), pliki rozłączne; T-0837 zależy od obu.
4. Restart backendu gry dla T-0864 i T-0835 (schemat zapisu 4) — ostrzec użytkownika.

## Decyzje
- T-0835 zamknięte decyzją użytkownika; dwa rzadkie findingi przeniesione do T-0871.
- Audio Sonniss zostaje wyłącznie lokalnie, nigdy w repo.
- Przed T-0842 serwer sieciowy nie może serwować `ui_candidates`.
- Kod prototypu T-0869 jest jednorazowy; braki: wybór odbiorcy Checks and Balances w wachlarzu, dwie karty strategii na gracza nietestowane, stary wygląd pod planszą i w oknach.

## Otwarte pytania
- Wybór dźwięków przez użytkownika — blokuje T-0854.
- Wygląd i zakres panelu transakcji — blokuje przepisanie T-0866/T-0867/T-0868.

## Pliki
src/api/{accounts,tables,app,actor,seats}.py; src/api/routers/{tables,battle,transactions}.py; src/core/{transaction,transaction_table,debt,game_state,turn_flow}.py; src/engine/{legal,actions_social,legal_social}.py
scripts/ui_sounds.py; frontend/src/shared/audio/**; frontend/src/pages/DevSoundsPage*; frontend/src/domains/battle/battleSound.ts; frontend/src/domains/game-shell/components/TurnControls/**
frontend/src/prototype/artDirection/** (branch prototype/art-direction, nie zmergowany)
docs/tickets/QUEUE.md; docs/tickets/T-{0863,0864,0869,0870,0835}*.md; docs/plans/ui-refactor.md; docs/PROGRESS.md; docs/handoff/ACTIVE.md
