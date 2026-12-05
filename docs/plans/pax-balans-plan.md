# Plan 3: balans dodatku PAX

Data: 2026-12-02. Realizacja **po** PAX 1.0 ([[pax-dodatek-plan]]). Część z botami wymaga etapu 7 z [[bot-ti4-plan]].

---

## 1. Cel

Sprawdzić, czy PAX:
- naprawdę ożywia karty, których nikt nie używa,
- nie tworzy kart lub frakcji wyraźnie za mocnych,
- nie ma połączeń, które psują grę,
- nie wydłuża partii za bardzo.

**Zasada:** nie zmieniamy kart na wyczucie. Najpierw podejrzenie, potem pomiar, dopiero na końcu zmiana i nowa wersja PAX.

---

## 2. Co już wiemy

Dane: 4930 czystych partii Thunder's Edge na 6 osób z AsyncTI4, oficjalne karty.
Sprawdziłem, jaki odsetek graczy kończył partię z daną technologią ogólną.

| Najrzadziej posiadane technologie | Gracze | Czy Black Spectrum je zmienia |
|---|---|---|
| [[pax-karty#Dacxive Animators\|Dacxive Animators]] | 3,8% | tak |
| [[pax-karty#Infantry II\|Infantry II]] | 5,0% | tak |
| [[pax-karty#Space Dock II\|Space Dock II]] | 5,1% | tak |
| [[pax-karty#Predictive Intelligence\|Predictive Intelligence]] | 6,1% | tak |
| [[pax-karty#Graviton Laser System\|Graviton Laser System]] | 6,8% | tak |
| [[pax-karty#Transit Diodes\|Transit Diodes]] | 7,3% | tak |
| [[pax-karty#Integrated Economy\|Integrated Economy]] | 8,2% | tak |
| [[pax-karty#Self-Assembly Routines\|Self-Assembly Routines]] | 8,5% | tak |

**Black Spectrum zmienia wszystkie 8 najrzadszych.** To potwierdza, że celuje w karty prawie nieużywane.

Dla porównania: [[pax-karty#Gravity Drive|Gravity Drive]] ma 70% graczy, [[pax-karty#Antimass Deflectors|Antimass Deflectors]] 44%, Carrier II 37%.
Na te liczby wpływają też technologie startowe frakcji.

Pełne tabele własności i wygranych dla każdej zastępowanej karty oficjalnej: [[pax-baseline-stats]].

### Czego nie wiemy
- Nie mamy danych z partii Black Spectrum, więc nie wiadomo, czy zmiany są za mocne.
- Autorzy Black Spectrum mają własne agendy. Połączenie ich kart z **agendami Absol** to nasz pomysł, którego ci autorzy najpewniej nie testowali.
- Rzadko używana karta nie zawsze jest słaba. Może być dobra w niewielu sytuacjach.

---

## 3. Podejrzane miejsca

To **hipotezy z czytania kart**, a nie stwierdzone błędy. Nie znalazłem przy tym oczywistej nieskończonej pętli, ale nie była to pełna analiza.

### Technologie i produkcja

| Nr | Połączenie | Dlaczego sprawdzić |
|---|---|---|
| T1 | [[pax-karty#Space Dock II\|Space Dock II]] + [[pax-karty#Integrated Economy\|Integrated Economy]] | Stocznia może liczyć się jak dom. Jeśli obejmuje to cały system, produkcja oddaje wydany żeton |
| T2 | [[pax-karty#Space Dock II\|Space Dock II]] + [[pax-karty#Sarween Tools\|Sarween Tools]] | Zniżka za stocznie w systemach domowych może rosnąć z każdą ulepszoną stocznią |
| T3 | [[pax-karty#Psychoarchaeology\|Psychoarchaeology]] + Prophet's Tears | Kilka odświeżeń technologii w rundzie, np. [[pax-karty#Production Biomes (hacan)\|Production Biomes]], [[pax-karty#Instinct Training (xxcha)\|Instinct Training]] |
| T4 | [[pax-karty#Infantry II\|Infantry II]] i odmiany + planety o małych zasobach | Zdobyta planeta od razu gotowa do wydania |
| T5 | [[pax-karty#X-89 Bacterial Weapon\|X-89 Bacterial Weapon]] + dowolne pojedyncze trafienie | Jedna zniszczona jednostka może usunąć całą obronę planety |
| T6 | [[pax-karty#Production Biomes (hacan)\|Production Biomes]] | 3 dobra bez kosztu żetonu |
| T7 | [[pax-karty#Instinct Training (xxcha)\|Instinct Training]] | Anulowanie karty akcji bez kosztu żetonu |
| T8 | [[pax-karty#Graviton Laser System\|Graviton Laser System]] + [[pax-karty#Magen Defense Grid\|Magen Defense Grid]] | Duża przewaga obrońcy może zniechęcać do ataków |

### Punkty i długość gry

| Nr | Połączenie | Dlaczego sprawdzić |
|---|---|---|
| V1 | Trudniejsze cele BSP | Dłuższa gra i większa przewaga bogatych frakcji |
| V2 | [[pax-karty#Support for the Throne\|Support for the Throne]] (B) | Pierwszy gracz dostaje 2 VP, więc może powstać wyścig |
| V3 | [[pax-karty#Shard of the Throne\|Shard of the Throne]] w trzech kopiach, jeśli wybierzesz A | Do 3 VP z reliktów |
| V4 | [[pax-karty#Overrule\|Overrule]] (B) | Działa tylko dla lidera z przewagą 2 VP, więc może powiększać jego prowadzenie |
| V5 | Agendy Absol dające lub odbierające VP | Nagłe zmiany w końcówce |

### Agendy i głosy

| Nr | Połączenie | Dlaczego sprawdzić |
|---|---|---|
| A1 | [[pax-karty#Bribery\|Bribery]] (B) + agendy Absol | 2 głosy za dobro oraz nagrody Absol za „najwięcej głosów” |
| A2 | [[pax-karty#Hack Election\|Hack Election]] (B) + agendy Absol | Zamiana głosów zmienia też, kto dostaje nagrodę |
| A3 | Ministrowie Absol + technologie BSP | Np. produkcja +4 i mocniejsze stocznie |
| A4 | [[pax-karty#Predictive Intelligence\|Predictive Intelligence]] (B) | Dużo głosów z samych struktur |

---

## 4. Pytania do autorów Black Spectrum

1. Czy przy [[pax-karty#Space Dock II|Space Dock II]] cały system liczy się jak dom, czy tylko planeta i stocznia? Czy [[pax-karty#Integrated Economy|Integrated Economy]] oddaje wtedy żeton?
2. Czy [[pax-karty#Sarween Tools|Sarween Tools]] liczy także stocznie traktowane jako „w domu” dzięki [[pax-karty#Space Dock II|Space Dock II]]?
3. Czy „jak w systemie domowym” wpływa na cele z warunkiem „poza domem”?
4. Jak rozumieć „proponent” i „dissenter” bez talii agend Black Spectrum?
5. Czy przechwyconą własną piechotę ogranicza zapas żetonów lub moment powrotu?
6. Czy są karty, które sami uważacie za zbyt mocne lub planujecie zmienić?

---

## 5. Jak sprawdzamy

### Krok 1: dziwne interakcje bez botów
- Testy każdego połączenia z rozdziału 3.
- Automatyczne losowe partie szukające: pętli bez końca, ujemnych wartości, darmowych akcji bez limitu, gry, która się nie kończy.
- Niejasna zasada idzie do autorów, a do czasu odpowiedzi do Twojej decyzji.

**Ten krok można zrobić od razu po PAX 1.0, bez mocnego bota.**

### Krok 2: PAX a oficjalna gra
Mocne boty grają te same układy na obu wersjach. Porównujemy:

| Miara | Punkt odniesienia z oficjalnej gry ludzi |
|---|---|
| Długość partii | średnio 5,13 rundy, 98% między 4. a 6. |
| Przewaga zwycięzcy | 43% partii różnicą 1 VP |
| Sekrety zwycięzcy | 2,66 |
| Wygrane frakcji | poziom równy to 16,7% |
| Użycie technologii | tabela z rozdziału 2 |
| Agresja | oczekiwane trafienia: zwycięzca 26,3, pozostali 19,0 |

Boty nie grają jak ludzie, dlatego najważniejsza jest **różnica między dwiema wersjami przy tych samych botach**.

### Krok 3: wpływ pojedynczej karty
- Partie z wersją B i te same partie z wersją O tej jednej karty.
- Zwykłe „kto ma kartę, wygrywa częściej” nie wystarcza, bo mocniejsi gracze mają więcej wszystkiego.
- Pełny test tylko dla podejrzanych kart. Przetestowanie wszystkich 224 trwałoby za długo.

### Krok 4: partie z ludźmi
- Po partii krótka ankieta: co było za mocne, nudne, niejasne, frustrujące.
- Zapis partii trafia do zestawu testów.
- Karta może być zrównoważona w liczbach i nadal psuć zabawę. Decyduje człowiek.

---

## 6. Kiedy uznajemy problem

Progi startowe, do zmiany po pierwszych pomiarach:

| Sygnał | Próg |
|---|---|
| Frakcja za mocna | ponad 22% wygranych przy co najmniej 1000 występach |
| Frakcja za słaba | poniżej 11% wygranych przy co najmniej 1000 występach |
| Karta za mocna | zmienia szansę wygranej o ponad 3 punkty proc. |
| Karta obowiązkowa | bierze ją ponad 70% graczy, których na nią stać |
| Karta martwa | używa jej mniej niż 5% graczy |
| Gra za długa | średnio ponad 1 rundę dłużej niż oficjalna |
| Pętla lub darmowa akcja bez limitu | zawsze błąd, jeden przypadek wystarczy |

**Ważne:** oficjalna gra też nie jest idealnie równa. W czystych partiach TE Argent Flight ma ok. 8% wygranych. PAX ma nie być gorszy od oficjalnej gry, a najlepiej lepszy.

Przy 1000 występach niepewność wyniku frakcji to ok. 2,3 punktu proc. Aby każda z ok. 30 frakcji wystąpiła 1000 razy, trzeba **ok. 5000 partii**.

---

## 7. Jak poprawiamy

Kolejność od najmniejszej zmiany:
1. Wyjaśnić zasadę, gdy problemem jest niejasność.
2. Zmienić liczbę: koszt, limit, wymaganie.
3. Dodać ograniczenie, np. wyczerpanie karty.
4. Przywrócić kartę oficjalną.
5. Napisać własną wersję karty. Tylko gdy nic innego nie działa.

Zasady:
- Jedna wersja PAX zawiera małą grupę zmian, żeby było wiadomo, co zadziałało.
- PAX 1.0 zostaje zamrożony, poprawki idą do 1.1, 1.2 itd.
- Każda zmiana ma powód, wynik przed i po oraz datę.
- Po zmianie bot jest sprawdzany w arenie i w razie potrzeby douczany.

---

## 8. Etapy

| Etap | Zakres | Warunek zakończenia |
|---|---|---|
| **B1** | Pytania do autorów i testy podejrzanych połączeń | Każda hipoteza z rozdziału 3 ma jasną zasadę i test |
| **B2** | Losowe partie szukające pętli i błędów | Brak pętli i darmowych akcji bez limitu |
| **B3** | Kilka partii z ludźmi | Lista uwag |
| **B4** | Porównanie PAX i oficjalnej gry mocnymi botami | Raport frakcji, kart i długości gry |
| **B5** | Testy pojedynczych podejrzanych kart | Decyzja dla każdej: zostaje, zmiana, powrót do O |
| **B6** | PAX 1.1, arena, douczenie bota | Lepszy wynik bez nowych problemów |

Etapy B1-B3 nie wymagają gotowego bota. B4-B6 robimy, gdy bot gra rozsądnie. Słaby bot nie umie wykorzystać mocnych połączeń i dałby fałszywy wynik.

---

## 9. Co możesz zrobić już teraz
- Zapisać, co wydało Ci się za mocne lub dziwne w partii z Black Spectrum.
- Wysłać autorom pytania z rozdziału 4.
