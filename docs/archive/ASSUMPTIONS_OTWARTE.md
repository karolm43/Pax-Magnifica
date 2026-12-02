# Otwarte `ASSUMPTION` i pytania do decyzji (2026-11-30)

Zestawienie wszystkich otwartych założeń (`ASSUMPTION`) oraz pytań z plików `.md` w repozytorium.
Rozstrzygnięte wcześniej pozycje (27) znajdują się w [ASSUMPTIONS_DO_DECYZJI.md](ASSUMPTIONS_DO_DECYZJI.md).

> **Zmiana wykonana automatycznie:** w [R41.md](../rules/R41.md#L39) usunięto nieaktualne założenie o 4 „ręcznych” celach (`MANUAL_OBJECTIVES`: `ancient_monuments`, `lost_outposts`, `dhw`, `dp`), ponieważ `MANUAL_OBJECTIVES` w `src/core/objective_progress.py` jest już puste, a dodatki planetarne, fragmenty reliktów i prawa w grze są śledzone w stanie gry.

---

## A. Mapa, setup, kolory i dane

1. **[R02.md:L21](../rules/R02.md#L21)** — Oznaczenie krawędzi planszy „Ring 3” z Map Appendix = pozycje `3xx` w map stringu AsyncTI4 (host wybiera numer pierścienia).
   - **Decyzja:** 3 jest git
2. **[R02.md:L96](../rules/R02.md#L96)** — Auto-przypisanie frakcji z kafelka domowego w map stringu (np. Milty): gracz w takim miejscu dostaje tę frakcję domyślnie (może zmienić).
   - **Decyzja:** ok
3. **[R02.md:L102-L106](../rules/R02.md#L102-L106)** — Kolejność kolorów graczy w rogach (konwencja wyświetlania, nie zasada TI4): `301`=red, `304`=green, `307`=white, `310`=blue, `313`=purple, `316`=yellow.
   - **Decyzja:** tak
4. **[R16.md:L46](../rules/R16.md#L46)** — Keleres na setupie: wybiera dokładnie 2 technologie (mniej tylko wtedy, gdy mniej jest dostępnych).
   - **Decyzja:** tak
5. **[R34.md:L14-L18](../rules/R34.md#L14-L18)** — Mapowanie `TriggerKind → WindowType` (D10): `when/after/before/instead` → `REACTION`; `at_start/at_end/during/action/unclassified` → brak okna (`None`).
   - **Decyzja:** OK, ale zawsze gdy coś się dzieje w grze (zdarzenie/efekt/trigger), musi być widoczna informacja dla graczy (zasada dopisana do `R34.md`).
6. **[R35.md:L19-L28](../rules/R35.md#L19-L28)** — Placeholdery `<color>` w notkach obietnic (`<color>_cf`, `<color>_sftt`) traktowane jako szablony (`TEMPLATE`), a nie brakujące referencje.
   - **Decyzja:** tak
7. **[R37.md:L58-L65](../rules/R37.md#L58-L65)** — **Pytanie:** Karta akcji z `source=codex1` w pliku homebrew `theodisi.json` jest ładowana jako kanoniczna `codex1`. Czy to prawdziwa karta Codex 1, czy błąd etykiety w pliku homebrew?
   - **Decyzja:** nie wiem jaka karta ale racze homebrew

---

## B. Karty strategii i Custodians

8. **[PROJEKT_KARTY_STRATEGII.md:L186](PROJEKT_KARTY_STRATEGII.md#L186)** — **Pytanie:** Timeout sieciowy / auto-pass — kiedy ustalamy politykę (na razie hot-seat)?
   - **Decyzja:** na potem jak zrobimy looby
9. **[PROJEKT_KARTY_STRATEGII.md:L187](PROJEKT_KARTY_STRATEGII.md#L187)** — **Pytanie:** Czy okno wyboru technologii (Technology box) ma być od razu uniwersalne (używane też przez inne źródła badań niż karta Technology)? (Rekomendacja w dokumencie: tak).
   - **Decyzja:** tak 
10. **[R30.md:L54-L57](../rules/R30.md#L54-L57)** — Lokalne adaptacje `rules_tirules/R_construction.md` i `R_warfare.md` pod zestaw `te` (Thunder's Edge) — czy akceptujesz je jako docelowe?
    - **Decyzja:** tak
    - **2026-11-30:** nieaktualne — upstream `tirules` ma już oficjalne wersje TE; pliki podmienione 1:1.
11. **[R30.md:L109-L112](../rules/R30.md#L109-L112)** — Leadership „Auto” (primary/secondary): kupuje MAKSYMALNĄ liczbę żetonów, na którą gracza stać i która mieści się w rezerwach, najtańszą płatnością (największe planety bez nadmiaru, potem TG).
    - **Decyzja:** tak
12. **[R30.md:L128-L131](../rules/R30.md#L128-L131)** — Diplomacy przy pustych rezerwach: żeton brany automatycznie w kolejności `tactic → fleet → strategy`, zamiast pytania gracza o pulę.
    - **Decyzja:** pytaj gracza auto taka pula
13. **[R30.md:L216](../rules/R30.md#L216)** — Kolejkowanie reakcji na secondary (UI): (a) kolejkuje tylko decyzje bez dodatkowego inputu (Don't follow / Follow bez wyborów); (b) zakolejkowany Follow na „darmowym” secondary (np. Trade) rozstrzyga się jak automatyczne darmowe rozstrzygnięcie.
    - **Decyzja:** nie chce że follow powoduje że już robisz tą akcje chyba nie zepsuje to za bardzo balansu bo nie widzisz co zrobił inny w kolejności normalnej w sensie kolejkuejsz a doperio w twojej turze się dzieje ale okno towóz normlanie
14. **[R52.md:L14-L16](../rules/R52.md#L14-L16)** — Custodians token na Mecatol Rex: (1) brak zwrotu wpływów przy rezygnacji z lądowania (tylko Undo); (2) warunek wysłania wojsk sprawdzany przy wyjściu z kroku Commit, a nie przy zdjęciu żetonu.
    - **Decyzja:** napraw

---

## C. Walka, Space Cannon, Produkcja, Ruch, Limity

15. **[R33.md:L97-L103](../rules/R33.md#L97-L103)** — Produkcja: umieszczanie jednostek naziemnych nie jest przywiązane do konkretnego producenta (planeta z dowolnym PRODUCTION przyjmuje jednostki z dowolnego producenta w systemie).
    - **Decyzja:** :tak
16. **[R38.md:L65-L69](../rules/R38.md#L65-L69)** — Space Cannon Offense „Auto” przydział trafień: najpierw wszystkie dostępne Sustain Damage (najdroższe statki pierwsze), potem najtańsze statki.
    - **Decyzja:** najpierw sustain potem fighery itd
17. **[R39.md:L56](../rules/R39.md#L56)** — Wybór konkretnych pojedynczych jednostek (poza typem i stanem uszkodzenia) nie jest modelowany.
    - **Decyzja:** ok
18. **[R39.md:L93](../rules/R39.md#L93)** — Odwrót przy pustych rezerwach (bez wskazania puli): żeton brany w kolejności `tactic → fleet → strategy`.
    - **Decyzja:** daj wybur użytkownikowi
19. **[R39.md:L95](../rules/R39.md#L95)** — Odwrót — domyślne cargo (bez wskazania): najpierw mechy, potem piechota, potem myśliwce z przestrzeni (do pojemności; bez jednostek z planet).
    - **Decyzja:** użytkownik wybiera
20. **[R39.md:L130](../rules/R39.md#L130)** — Dimensional Tear (Mahact/Cabal): opis w danych mówi „6 fighters”, ale w silniku nie ma osobnego wyjątku poza standardowym limitem.
    - **Decyzja:** tak, zamodelować dla Cabal (usunąć wzmiankę o Mahact)
21. **[R40.md:L10](../rules/R40.md#L10)** — Bombardment „Auto” przy współistnieniu: domyślny cel to kontroler planety (jeśli ma tam jednostki naziemne), inaczej pierwszy obrońca.
    - **Decyzja:** gracz wybiera kogo bombarduje 
22. **[R40.md:L20-L21](../rules/R40.md#L20-L21)** — Współistnienie podczas inwazji: (a) tylko wysłanie jednostek (commit) przez kontrolera rozpoczyna walkę z współistniejącymi; (b) „Auto” dla trzeciego gracza-najeźdźcy nie rozpoczyna dodatkowych walk z współistniejącymi.
    - **Decyzja:** A player who controls a planet may start a ground combat against a coexisting player during the invasion step of a tactical action.6,7 A player who is coexisting on a planet may start a ground combat against the player that controls that planet during the invasion step of a tactical action.
23. **[R40.md:L40](../rules/R40.md#L40)** — Bombardment dotyczy tylko STATKÓW w przestrzeni (mech z Bombardment, np. L1Z1X, nie jest modelowany).
    - **Decyzja:** no to dodaj
24. **[R42.md:L15](../rules/R42.md#L15)** — Fleet pool „Auto” sugestia usuwania nadmiaru: najtańsze statki pierwsze (wybór należy do gracza).
    - **Decyzja:** ok
25. **[R46.md:L42](../rules/R46.md#L42)** — Stosy kart: relikty, agendy i cele nie śledzą jeszcze stosów w `GameState`, a talia kart akcji pokazuje pełną pulę przed przejściem setupu.
    - **Decyzja:** to zrób pełny setup shuffle itd

---

## D. Transakcje i wiążące umowy

26. **[R47.md:L39-L41](../rules/R47.md#L39-L41)** & **[L72](../rules/R47.md#L72)** — Transakcje z botem: bot odpowiada natychmiast (`bot_accepts`), nie wykłada własnych przedmiotów (ocenia stół po kliknięciu Ready przez człowieka), a negocjacje w UI zaczyna gracz aktywny.
    - **Decyzja:** boty potem
27. **[R47.md:L146](../rules/R47.md#L146)** — Wiążąca umowa na strzał (deal shot): bez opcjonalnych dodatków (Plasma Scoring, Graviton Laser System, dodatkowe kości).
    - **Decyzja:** tak
28. **[R47.md:L153](../rules/R47.md#L153)** — Wiążąca umowa na głosowanie: wydaje WSZYSTKIE gotowe planety z wpływami dającego („Auto” dozwolone).
    - **Decyzja:** tutaj musimy pomyśleć bo gracze mogą się dogadać ale zróbmy to słownie po prostu zwykł deal i tyle nie róbmy wiążacych na głosy

---

## E. Architektura hooków, STOP i gra sieciowa

29. **[R43.md:L86-L90](../rules/R43.md#L86-L90)** — Architektura hooków: (a) 5 typów hooków i kolejność rozstrzygania; (b) komponent bez hooka ⇒ `MANUAL` (operator rozstrzyga) zamiast twardej blokady; (c) kolejność wdrożenia: karty akcji → proste frakcje → złożone frakcje → agendy.
    - **Decyzja:** wszystkie komponenty docelowo w silniku (jak w #33), bez MANUAL dla kart akcji
30. **[R43.md:L158-L166](../rules/R43.md#L158-L166)** — Model STOP: (a) jeden model (sieć + boty), bez osobnego trybu solo/hot-seat i bez pytania samych posiadaczy (wyciek informacji); (b) STOP działa do rzutu kośćmi / odkrycia karty / dobrania z talii; (c) cofnięcie o 1 krok do ostatniego checkpointu; (d) jednolita pauza ochronna 1–2 s; (e) filtr publiczny tylko po informacjach jawnych.
    - **Decyzja:** tak
31. **[R44.md:L58](../rules/R44.md#L58)**, **[L75](../rules/R44.md#L75)**, **[L101](../rules/R44.md#L101)**, **[L116](../rules/R44.md#L116)**, **[L130](../rules/R44.md#L130)**, **[L158-L162](../rules/R44.md#L158-L162)** — Sieciowość: token na miejsce (invite link) jako tożsamość (reset przy restarcie), brak roli `observer`, idempotencja przez `seq`, push updates zamiast pollingu, timeout i przejęcie przez bota/pass przy nieobecności gracza.
    - **Decyzja:** poten

---

## F. Agendy, karty akcji i okna reakcji

32. **[R51.md:L23-L25](../rules/R51.md#L23-L25)** — Agendy: typ wyniku wyliczany z `target` w tekście karty; pozostałe (`manual`) rozstrzyga operator, a silnik zlicza głosy.
    - **Decyzja:** nie — wszystkie oficjalne agendy mają być rozstrzygane przez silnik (sprawdzić oficjalne agendy)
33. **[R53.md:L15-L17](../rules/R53.md#L15-L17)** — Karta akcji z oknem ACTION bez efektu w silniku: zagrywana i odrzucana jako akcja (`implemented=false`), efekt robi operator (alternatywa: twarda blokada zagrania).
    - **Decyzja:** wszystkie karty mają efekt w silniku
34. **[R53.md:L23](../rules/R53.md#L23)** — Plague: próg 6+ na d10; Lucky Shot / Insubordination / Spy / Plague nie mogą celować w siebie.
    - **Decyzja:** tak tylko w innego gracza
35. **[R53.md:L80](../rules/R53.md#L80)** — Archaeological Expedition: odkryte karty nie są rozstrzygane (dodatki/żetony idą na stos odrzuconych).
    - **Decyzja:** tak
36. **[R53.md:L128](../rules/R53.md#L128)** — Fighter Conscription: przy przekroczeniu pojemności w wielu systemach otwiera się po jednym oknie `CAPACITY` naraz.
    - **Decyzja:** tak
37. **[R53.md:L132](../rules/R53.md#L132)** — Pirate Contract: neutralne statki mają standardowe limity plastiku (`UNIT_CAP_BY_ASYNC_ID`), myśliwce/piechota bez limitu.
    - **Decyzja:** tak
38. **[R53.md:L189-L192](../rules/R53.md#L189-L192)** — `AgendaStep.COUNTED`: wynik czeka na potwierdzenie mówcy TYLKO gdy ktoś ma kartę reakcji na ten moment (`PAUSE_BEFORE_RESOLUTION_ALWAYS=False` — ujawnia obecność karty; `True` = jednolita pauza).
    - **Decyzja:** true
39. **[R53.md:L250](../rules/R53.md#L250)** — Crisis: „start of turn” pominiętego gracza wykonało się już w `end_turn` (bez pauzy przed nim); pominięta tura nie emituje „end of turn”.
    - **Decyzja:** tak
40. **[R53.md:L262](../rules/R53.md#L262)** & **[L377](../rules/R53.md#L377)** — Skilled Retreat: cargo jak przy odwrocie (mechy → piechota → myśliwce, choć ruling mówi że myśliwce lecą bez transportu); żeton przy pustych rezerwach „Auto” = `tactic → fleet → strategy`.
    - **Decyzja:** tak
41. **[R53.md:L269](../rules/R53.md#L269)** — Courageous to the End: niszczy NAJTAŃSZE statki przeciwnika; grywalna tylko gdy walka trwa dalej po stracie.
    - **Decyzja:** gracz zawsze wybiera i auto
42. **[R53.md:L295](../rules/R53.md#L295)** — Sabotage / okno reakcji: (a) bez talii kart akcji nie ma czekania; (b) `ACTION_CARD_PLAYED/WHEN` odpala się po puszczeniu; (c) anulowanie nie odpala „after component action”; (d) uprawnieni = mający kartę w chwili zagrania; (e) spasowany gracz nie zagra Sabotage w tym oknie.
    - **Decyzja:** to napraw spasowany tez moze zagrać sabotage
43. **[R53.md:L306](../rules/R53.md#L306)** — Public Disgrace: grana przez HOLD (cofnięcie) tuż po wyborze karty strategii.
    - **Decyzja:** ale można też normalnie zagrać
44. **[R53.md:L309](../rules/R53.md#L309)** — Crash Landing: tylko w walce kosmicznej (nie po Space Cannon / karcie).
    - **Decyzja:** nie napraw, może być po karcie space cannon
45. **[R53.md:L372](../rules/R53.md#L372)** — Refit Troops: niewybranie mecha = „Do not place” (opcjonalny wybór, nie „Auto”).
    - **Decyzja:** nie no 1 albo 2 nie możesz dać 0
46. **[R54.md:L30](../rules/R54.md#L30)**, **[L44](../rules/R54.md#L44)**, **[L50](../rules/R54.md#L50)**, **[L61](../rules/R54.md#L61)**, **[L70](../rules/R54.md#L70)**, **[L101](../rules/R54.md#L101)** — Silnik okien reakcji (`R54`): jedno okno naraz; pasek reakcji nie wydłuża okna poza „do następnej zatwierdzonej akcji”; boty pasują automatycznie; notki na ręce liczą się do „ktoś może zareagować”, ale pytani są tylko gracze z kartami akcji; auto-pass oceniany raz przy otwarciu; „More time” = +10 s raz na gracza na okno; deklaracja „turn” wygasa przy zmianie gracza/fazy; „has not finished resolving” = funkcja hooka nadal się wykonuje.
    - **Decyzja:** tak

---

## G. Frakcje i efekty wizualne

47. **[R62.md:L266](../rules/R62.md#L266)** — Titans (*Tungstantus*): „Auto” = włączony (+1 TG przed płatnością).
    - **Decyzja:** ale chce info
48. **[R62.md:L269](../rules/R62.md#L269)** — Titans (*Slumberstate Computing*): pozwolenie na sleeper token na cudzej planecie ograniczone do fazy akcji.
    - **Decyzja:** tak
49. **[R62.md:L278](../rules/R62.md#L278)** — Creuss (*Dimensional Splicer*): „Auto” cel = najdroższy statek przeciwnika bez możliwości anulowania trafienia, inaczej najdroższy statek.
    - **Decyzja:** gracz wybierta i auto
50. **[R62.md:L317](../rules/R62.md#L317)** — Nomad (*The Cavalry*): „Auto” wybór statku = grupa nie-fighterów o najgorszej wartości bojowej.
    - **Decyzja:** gracz wybiera i auto
51. **[R62.md:L354](../rules/R62.md#L354)** — Mahact (*Armed Forces Standardization*): utrzymuje ≤3 żetonów i pyta posiadacza o każdy obcy żeton (zostawić / oddać).
    - **Decyzja:** tak
52. **[R62.md:L386](../rules/R62.md#L386)** — Keleres (*The Tribunii*): liczba „2” startowych technologii z `RULES.md` 16a (brak tekstu karty Codex III w assetach).
    - **Decyzja:** tak choose 2 non-faction technologies owned by other players.
53. **[R62.md:L388](../rules/R62.md#L388)** — Keleres (*Law's Order*): nieoferowane, gdy żadne prawo nie jest w grze.
    - **Decyzja:** tak
54. **[R62.md:L389](../rules/R62.md#L389)** — Keleres (*Executive Order*): wyczerpana planeta Keleres daje `max(influence, resources)` głosów (jedną wartość, nie sumę).
    - **Decyzja:** tak (`max(influence, resources)`)
55. **[R62.md:L395](../rules/R62.md#L395)** — Keleres (*Odlynn Myrr*): gracz, który nie mógł głosować, liczy się jako wstrzymujący się (abstaining).
    - **Decyzja:** tak
56. **[R62.md:L398](../rules/R62.md#L398)** — Keleres (*Omniopiares*): opłata raz na planetę i inwazję; jednostki postawione przez komponent kosztują tyle, ile właściciel jeszcze może zapłacić.
    - **Decyzja:** nie — opłata 1 wpływu za każdego mecha osobno (4 mechy = 4 osobne opłaty) i TYLKO przy zwykłym Commit Ground Forces (jednostki postawione kartą/komponentem bez kroku Commit nie płacą)
57. **[R62.md:L400](../rules/R62.md#L400)** — Keleres (*Custodia Vigilia*): w głosowaniach „elect planet” klikalny jest `PlanetCard` w pasku wyboru (brak na mapie).
    - **Decyzja:** tak
58. **[R62.md:L409](../rules/R62.md#L409)** — Deepwrought (*Oceanbound*): odrzucane najpierw wyczerpane karty oceanu; dobierana najniższa wolna karta.
    - **Decyzja:** tak
59. **[R62.md:L414](../rules/R62.md#L414)** — Deepwrought (*Aello*): płatność „Auto” nigdy nie włącza zniżki Aello.
    - **Decyzja:** ręczne (zostawić tak jak jest: „Auto” nie włącza Aello)
60. **[R62.md:L415](../rules/R62.md#L415)** — Deepwrought (*Ta Zern*): kopia z *Valefar Assimilator* (Nekro) nie jest usuwana (purged).
    - **Decyzja:** ok (żeton Valefar nie jest usuwany z gry, ale traci skopiowaną technologię i przestaje działać, dopóki Nekro nie skopiuje nowej)
61. **[R62.md:L422](../rules/R62.md#L422)** — Deepwrought (4 założenia): (1) startowe badanie bez skipów; (2) Carrina „non-home planet” = poza każdym systemem domowym; (3) Research Team / wybór współistnienia pytane tylko przy obecności jednostek innego gracza (nie neutralnych) lub kontroli Deepwrought; (4) Eanautic przesuwa po jednej planecie na użycie (min. 1 mech).
    - **Decyzja:** (1) tak, (2) tylko planety na planszy (poza systemami domowymi, bez off-board jak Custodia Vigilia), (3) tak, (4) tak
62. **[R64.md:L71](../rules/R64.md#L71)** — Efekty wizualne bombardowania: źródło wiązki wybierane po stronie klienta (`war sun > dreadnought > flagship`).
    - **Decyzja:** tak

---

## H. Bot AI

63. **[R36.md:L40-L45](../rules/R36.md#L40-L45)** — **Pytanie:** Czy zestaw poziomów trudności bota `["EASY", "NORMAL", "HARD"]` jest OK, czy wolisz inny (np. VERY_HARD, polskie nazwy, skala 1–5)?
    - **Decyzja:** : odkładamy na razie bota
64. **[R65.md:L11](../rules/R65.md#L11)**, **[L34](../rules/R65.md#L34)**, **[L40-L46](../rules/R65.md#L40-L46)**, **[L56](../rules/R65.md#L56)**, **[L67](../rules/R65.md#L67)**, **[L69](../rules/R65.md#L69)**, **[L82](../rules/R65.md#L82)** & **[bot/PLAN.md:L35](../bot/PLAN.md#L35)** — Po ludzkim Undo bot decyduje od nowa; budżety czasu (2 s / 10 s) i `combat_round_gap_s = 4 s` w `engine_config.json`; bezpieczne ruchy domyślne (65.4) i proste warianty generatora (`legal_tactical.py`).
    - **Decyzja:** na razie bota odkładamy
