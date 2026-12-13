## Stan
HEAD `ee9da5b9`; niezacommitowany block 77 w `docs/PROGRESS.md` (scribe) — orchestrator commituje go razem z tym plikiem. Lobby T-0466..T-0483 i sweep/playtest domknięte; szczegóły per ticket w `docs/tickets/QUEUE.md`.
## Zrobione
- `1fcabbae` T-0459 window sweep verify: 13 otwartych findings, gate row E 22->13, `docs/audit/2026-12-13/WINDOWS_VERIFY.md`.
- `ee9da5b9` T-0345 agent playtest: 4 gry do zwycięzcy, 0 stalli, 21 findings PT-01..PT-21, `docs/audit/playtest_2026-12-13/REPORT.md`, gate `playtest_agent`=21.
## Do zrobienia
- Director (Opus High, nowa sesja): bilety naprawcze z `WINDOWS_VERIFY.md` grup A-K + S1/S2 oraz PT-01..PT-21; priorytet PT-15 (tekst celu PAX), PT-16 (backend: banner reakcji nazywa followera graczem karty), PT-03 (stackowanie okien nad exploration/relic), S1 (błędny komponent Riftmeld vs The Stillness of Stars).
- Dwa bilety toolingowe: (a) window sweep ładuje save'y flows z szybkimi oknami reakcji/fake-clock `opened_at` (~25 fałszywych czerwonych kluczy); (b) playtest harness: end shot czeka 1,2 s (powinien czekać na Continue), 400 ms settle łapie fade-iny, zaparkowana mysz zostawia tooltipy, sidecar czytany po screenshocie. Plus T-0257 (greedy night run + fuzz corpus), nadal otwarty — patrz Otwarte pytania.
- Restart backendu przed ręczną grą (routes lobby, `undo_policy`).
## Decyzje
- T-0257 wg własnego warunku startuje dopiero po commitach napraw findings okienkowych; nie ignorować bez decyzji usera.
- Designer trial na Ember działa dla małego/średniego UI, duży rewrite T-0474 dostał 6/10 — dla dużych Opus albo ekstra runda review.
- Preferencje designu usera: home portrait lewo z fade-right, przyciski prawo, `main_menu.jpg` widoczne, portrety `object-fit: contain` zoom 1.05 bez przycinania, losowa kolejność niewidoczna, styl Chronicle (`frontend/src/domains/chronicle/chronicleTokens.css`); edycje biletów/QUEUE: UTF-8 bez BOM.
## Otwarte pytania
- T-0257: czy user potwierdza uruchomienie teraz mimo warunku, czy dopiero po fixach findings? Blokuje: brak potwierdzenia.
- Leady niezweryfikowane: labelki confirm ofert mogą nie zgadzać się z kartą (Viscount Unlenn, Subatomic Splicer, 4X41D); official-6p seq 474/647 „decide on pending offers” bez okna; N1, T-0457, T-0458 wymagają manual checków.
- T-0469: `factionOffers` widoczne dla każdego seatu w `GET /lobby` (poufne?) + host PATCH bypass; T-0470: lobby log forkuje własny store zamiast `core.chat.ChatLog`; T-0471: listing tags z globalnych źródeł, UDP responder bez locka, spectator slots nigdy nie wygasają, brak noty R44 dla watch.
- T-0475: one-frame flash kontrolek przy cold reload `/game` dla spectators, `?watch=1` nadpisuje seat token; T-0481: prop `FactionSummary hideLeaders` + export library `LabAction`; T-0482: DS `Tabs.List` nie przekazuje `activateOnFocus`; T-0476: „N/M seated” liczy tylko humans.
- Starsze (szczegóły w QUEUE / poprzednim ACTIVE): T-0447, T-0449, T-0464, T-0452, T-0457, T-0462.
## Pliki
- docs/handoff/ACTIVE.md
- docs/PROGRESS.md (block 77, niezacommitowany)
- docs/audit/2026-12-13/WINDOWS_VERIFY.md
- docs/audit/playtest_2026-12-13/REPORT.md
- fuzz_reports/windows/verify_red_checks.md (scratch, git-ignored), fuzz_reports/playtest/ember_findings.md, fuzz_reports/playtest/opus_*.md; stare outputy `fuzz_reports/playtest/*_2026-12-12`
