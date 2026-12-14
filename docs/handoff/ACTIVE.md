## Stan
Sesja orkiestratora 2026-12-14 domknięta; HEAD `85b7edfc`. Następny krok: director w nowej sesji (przez Tab).
równoległa sesja: lore + blok 81 (Milty) - nie moje
Restart backendu wymagany przed ręczną grą (T-0510..T-0513: zmiany stanu/tras).
## Zrobione
- Zacommitowane w tej sesji (`git log 85ead772..85b7edfc`, bez 3 commitów równoległej sesji `4daab3f1/16e0003e/c253415a`):
- T-0510: bots-only no bluff, linia R54.
- T-0511: secret draw-two offers per seat, `factionPicked`, guard startu `check_draw_two_picks`.
- T-0512: lobby lifecycle guards, utrwalona flaga `game_started`, spectator expiry, seat registry clock.
- T-0513: lobby chat na `ChatLog`.
- T-0515: focus restore, inert pills.
- T-0519: codex leaders raz, lobby seat count, home a11y, DS Tabs.
- T-0520: HUD bottom stack przy 1280.
- T-0521: battle pill w tray, StrictMode-safe pill numbers, Technology overlay chowany pod scenami, hero moments block.
- T-0499: production badge, Status cue, Technology corners.
- T-0523: shell screenshot audit + centred check; follow-up `8085d93f`: lobby wait + harness errors fail the run.
- T-0524: `docs/audit/2026-12-14/SHELL_REVIEW.md`.
- T-0525: `FactionPreview` + modal.
- T-0526: faction preview window layout, Codex page w tej samej scenie.
- T-0527: lobby draft table, starting-tech chooser, e2e selectors po T-0518; `npm run e2e` 12/12.
- T-0528: draft-table look.
- T-0529: ds scene shell, exploration + relic reveal.
- T-0504: `docs/audit/2026-12-14/STALE_DUMPS.md`.
- PROGRESS entry `0cfdf654` (do T-0529, bez T-0521/T-0504).
## Do zrobienia
- (1) REGRES R1 z T-0504: `KeyError: 'neutral'` w AFB.
- `core/battle.py:913-917` `resolve_afb` woła `firmament.assail_modifier` dla każdej strony, także neutralnej; assail -> `puppeted(state,'neutral')` -> `state.players['neutral']`.
- Wprowadzone przez T-0448 (`1b92ad47`, 2026-12-13) — bezpośrednie wywołanie z pominięciem `rules_hooks` (reviewer T-0448 zgłaszał jako nit). Sprawdzić inne miejsca wywołań z T-0448.
- Uwaga usera: neutral nigdy nie może być właścicielem ani celem plota, więc Assail nie powinien być rozpatrywany, gdy którakolwiek strona jest neutralna. Dotyczy też prawdziwych gier (walka z neutralnymi jednostkami).
- (2) R2: `held_release` illegal probe zmienia `reaction_prefs.responded` (2 dumpy, start-of-turn pause, podejrzani T-0449/T-0485/T-0398).
- (3) R3: `space_cannon.py:1276` assert `pending_window` w continuation po destruction (pax combat 45).
- (4) Z `SHELL_REVIEW.md`: ticket menu głównego; migracje scen na powłokę T-0529 (production, invasion, battle, technology, council).
- (4) SC-01: wąska kolumna banera reakcji nad Technology; SC-17/18: okno walki/Rady schowane pod produkcją.
- (5) T-0257 (nocny audyt: korpus fuzz raz + gry greedy do 10 VP) — DOPIERO po naprawie R1 (user decision 2026-12-14).
- Otwarte pytanie z 2026-12-09 ws. T-0257: jedna gra 6p = ~48 min, zawęzić zakres.
- (6) Drobne follow-upy w wierszach `QUEUE.md`: T-0527 drugie kliknięcie Choose po wyborze technologii kasuje techy.
- T-0528: przy 1366 ostatni wiersz Seat 4 w przewijanej liście; T-0521: nieaktualny komentarz `PillTray.test.tsx:151-153`.
- e2e: jeden przebieg zakończył się podpowiedzią raportu — możliwy flake.
## Decyzje
- User 2026-12-14: designer i reviewer na Muse Ember (`opencode-go/muse-ember-1.1-free#high`, override modelu w subagent).
- Po T-0504 T-0257 czeka na naprawę R1 (user decision 2026-12-14).
- Milty draft to następny blok (już rozpisany w równoległej sesji).
- Obserwacja orkiestratora: Muse Ember 2/15 ticketów przy pierwszym podejściu, średnio ~2 rundy.
- Designer wymaga kontroli zrzutów przez Opus (4/6 miało widoczne wady); reviewer dobry na kodzie, nie łapie e2e/wizualnych.
## Otwarte pytania
- Brak blokujących.
- Ewentualnie zakres T-0257 (patrz Do zrobienia pkt 5).
## Pliki
- docs/handoff/ACTIVE.md
- docs/audit/2026-12-14/SHELL_REVIEW.md
- docs/audit/2026-12-14/STALE_DUMPS.md
- docs/tickets/QUEUE.md
