## Stan
HEAD `952fa7f2`; niezacommitowany: block 76 w `docs/PROGRESS.md` (pisze scribe) — orchestrator commituje go razem z tym plikiem. Lobby T-0466..T-0483 domknięte i scommitowane (`a94639c9..952fa7f2`); szczegóły per ticket w wierszach `docs/tickets/QUEUE.md`.
## Zrobione
- T-0466..T-0483 (lobby): commity `a94639c9..952fa7f2`, w tym T-0476 rich rows w lobby browserze (HEAD).
- T-0459 kroki 1-2 zrobione wcześniej: stare shots do `fuzz_reports/windows/shots_2026-12-13-pre`, flows index przebudowany — ale frontend od tego czasu mocno się zmienił.
## Do zrobienia
- T-0459 krok 3: `cd frontend && npm run e2e:windows` (~1 h, sam na CPU) + `scripts/window_sheets.py`, eye review (Ember czyta wszystkie sheets, jeden Opus explore weryfikuje), `WINDOWS_VERIFY.md`, `gate_manual.json`, `gate --write`; przebudować flows index ponownie, jeśli ticket wymaga zgodności indexu z kodem.
- Potem T-0345 agent playtest (`fuzz_reports/playtest` najpierw wyczyścić, zachować datowaną kopię), na końcu T-0257.
- Restart backendu przed ręczną grą: nowe routes `/lobby/deal-factions`, `/lobby/chat`, `/lobby/watch`, `/saves/{name}/story` oraz `GameState.undo_policy`.
## Decyzje
- Kolejność (user 2026-12-13, `docs/tickets/QUEUE.md`): T-0459 krok 3 -> T-0345 -> T-0257.
- Designer trial na Muse Ember (`model=opencode-go/muse-ember-1.1-free#high`) działa dla małego/średniego UI (7-9/10 po rundach review), ale duży rewrite lobby-room T-0474 dostał 6/10 (porzucone testy/features) — dla dużych rewrite'ów Opus albo ekstra runda review.
- Preferencje designu usera: home portrait po lewej z fade-right, przyciski po prawej, tło `main_menu.jpg` musi zostać widoczne, portrety nigdy nieprzycięte (`object-fit: contain`, gentle zoom 1.05), losowa kolejność niewidoczna, styl Chronicle mile widziany (wspólny `frontend/src/domains/chronicle/chronicleTokens.css`).
- Edycje biletów/QUEUE: Python/PowerShell UTF-8 bez BOM.
## Otwarte pytania
- T-0469: `factionOffers` widoczne dla każdego seatu w `GET /lobby` (czy oferty są prywatne?) + host PATCH bypass.
- T-0470: lobby log forkuje własny store zamiast `core.chat.ChatLog`; T-0471: listing tags z globalnych źródeł, UDP responder bez locka, spectator slots nigdy nie wygasają, brak noty R44 dla watch.
- T-0475: one-frame flash kontrolek przy cold reload `/game` dla spectators; `?watch=1` nadpisuje istniejący seat token.
- T-0481: prop `FactionSummary hideLeaders` + export library `LabAction`; T-0482: DS `Tabs.List` nie przekazuje `activateOnFocus`; T-0476: „N/M seated” liczy tylko humans.
- Starsze (szczegóły w QUEUE / poprzednim ACTIVE): T-0447, T-0449, T-0464, T-0452, T-0457, T-0462.
## Pliki
- docs/handoff/ACTIVE.md
- docs/PROGRESS.md (block 76, niezacommitowany)
- docs/tickets/QUEUE.md (wiersze T-0466..T-0483 + follow-upy dyrektora)