# Plan 2: bot do Twilight Imperium 4

Data: 2026-12-02. Realizacja **po** dodatku PAX ([[pax-dodatek-plan]]).
Liczby z dopiskiem **(szac.)** to szacunki. Pozostałe pochodzą z pomiarów, danych albo podanych źródeł.

Update 2026-12-23: the order of the work and the findings (weak points of `greedy`, speed, fair comparison) are in `docs/plans/bot-architecture.md`, sections `Findings of 2026-12-23` and `Order and gates`. The speed numbers below are from 2026-12-02 and must be measured again after T-0900.

---

## 1. Cel

Domyślny stół: 6 graczy, w tym 2 ludzi i 4 boty. Bot:

- gra o zwycięstwo i planuje całą partię,
- rozumie cele, ekonomię, ruch, walkę, karty, agendy i handel,
- działa na oficjalnych zasadach i na PAX,
- widzi tylko to, co człowiek na jego miejscu,
- potrafi wyjaśnić swoje decyzje.

**Jakość jest ważniejsza niż czas myślenia.**

### Podjęte decyzje

| Temat | Decyzja |
|---|---|
| Sieci neuronowe, GPU, zewnętrzne LLM-y | Dozwolone. Stare zakazy usuwamy z `docs/bot/PLAN.md` i `docs/rules/R65.md` |
| Wybór ruchu | Planowanie i symulacja. LLM nigdy nie wybiera ruchu sam |
| Blef i łamanie niewiążących obietnic | Dozwolone, zależnie od osobowości. EASY nigdy nie zdradza |
| Ukryte karty | Bez podglądania. Bot losuje możliwe karty rywali |
| Współpraca botów | Nie dzielą się ukrytą wiedzą i nie grają w zmowie przeciw ludziom |

### Przełącznik czasu

| Tryb | Limit na ważną decyzję |
|---|---|
| Szybki | 10 s |
| Standard | 60 s |
| **Głęboki (domyślny)** | 3 min |
| Bez limitu | aż wynik się ustabilizuje, maks. 10 min |

- Ważna decyzja: plan rundy, karta strategii, duży atak, kluczowa agenda.
- Drobne wybory są zawsze szybkie.
- Bot kończy wcześniej, gdy jeden plan wyraźnie wygrywa, i liczy także w turach innych graczy.

---

## 2. Założenia startowe

Przed startem tego planu działają:
- tworzenie i symulowanie gry bez serwera,
- pełna lista ruchów bota, razem z komponentami, reakcjami i handlem,
- arena bot kontra bot,
- prosty bot wzorcowy `greedy`, który patrzy o jeden ruch w przód,
- zamrożony zestaw PAX 1.1.

Etapy 1-8 można zaczynać na oficjalnych zasadach. Na PAX czeka dopiero długie uczenie (etap 9).

---

## 3. Co wiemy z pomiarów silnika

Pomiar z 2026-12-02: Ryzen 5 5600 (6 rdzeni, 12 wątków), 4 graczy, 3. runda, losowe ruchy.

| Pomiar | Wynik |
|---|---|
| Wykonanie jednego ruchu z pełnymi zasadami | ok. 16 ms |
| Lista ruchów przy wyborze aktywacji | 2,4-13 s |
| To samo z istniejącym `memoize_hooks()` | 0,15-0,7 s, w 15/15 prób identyczna lista |
| Kopia stanu gry | ok. 0,5 ms |
| Ruchów w rundzie | ok. 140 przy 4 graczach, ok. 210 przy 6 (szac.) |

**Wnioski:**
- Najpierw trzeba przyspieszyć silnik.
- Po przyspieszeniu 60 s daje ok. 50-100 symulacji rundy dla 6 graczy (szac.). To dość na porównanie kilkunastu planów, ale za mało na klasyczne MCTS, które potrzebuje tysięcy symulacji.

---

## 4. Źródło danych 1: `data.local/asyncti4/statistics.json`

### Co to jest
Eksport partii z AsyncTI4: 229 MB, **27 524 partie**, 155 461 zapisów graczy, od maja 2022 do 1 grudnia 2026.
Zakończonych jest 26 106, w toku 1418.

| Poziom | Dostępne pola |
|---|---|
| Partia | tryby i dodatki, mapa, runda, odkryte cele, prawa, niewybrane karty strategii, próg VP, zwycięzca, daty |
| Gracz | frakcja, VP, zdobyte cele, technologie, żetony, zasoby i wpływy, cechy planet, relikty, liderzy, dobra i towary, liczba kart, ostatnia karta strategii, liczba tur, trafienia oczekiwane i rzeczywiste |

**Nie ma:** kolejnych ruchów, pozycji jednostek, przebiegu walk, handlu i głosowań.
Zapis pokazuje **stan końcowy**, a dla partii w toku stan z chwili eksportu.

### Które partie nadają się do nauki

| Zbiór (6 graczy, 10 VP, jeden zwycięzca) | Partie |
|---|---|
| Czyste Prophecy of Kings | 5981 |
| **Czyste Thunder's Edge** | **4930** |
| Twilight's Fall | 711 |
| Discordant Stars | 612 |
| Absol | 113 |

Ok. 40% wszystkich zakończonych partii ma inne tryby lub zmienione zasady. Nie wolno mieszać ich bez oznaczenia.

### Najważniejsze wnioski

Pierwsze trzy wiersze pochodzą z czystych partii TE. Pozostałe z nieco szerszego zbioru 6046 partii TE, w którym był niewielki dodatek innych trybów.

| Fakt | Znaczenie dla bota |
|---|---|
| 66% partii kończy się w 5. rundzie, 98% między 4. a 6. | Plan VP sięga końca gry już od pierwszej rundy |
| Sekrety: zwycięzca 2,66, pozostali 1,63 | Osobna ścieżka planowania dla sekretów |
| Średnia długość: 5,13 rundy | Horyzont planu to ok. 5 punktowań |
| Cele I stopnia: 4,07 do 3,40 | Podstawa wyniku |
| Cele II stopnia: 0,59 do 0,16 | Tylko gdy są realne |
| Custodian i Imperial: 0,52 do 0,29 | Mecatol ma znaczenie, ale sam nie wygrywa |
| 43% zwycięstw różnicą 1 VP | Liczy się kolejność punktowania i blokowanie jednego punktu |
| Wpływy 15,8 do 13,2, zasoby 16,9 do 14,5 | Potrzebne są oba, nie tylko produkcja |
| Oczekiwane trafienia 26,3 do 19,0 | Bot nie może być bierny |
| Ostatnia karta: Imperial 28,6%, Leadership 23,6%, Diplomacy 20,5%, Trade 8,0% wygranych | Wybór karty w końcówce wymaga głębokiej analizy |

To zależności, a nie dowód przyczyny. Na przykład Imperial często bierze ktoś, kto już prowadzi.

### Szanse zdobycia celów (oficjalne, TE)
Odsetek graczy, którzy zdobyli cel po jego odkryciu:
- **Łatwe:** Engineer a Marvel 87%, Make History 82%, Populate the Outer Rim 80%, Expand Borders 78%, Raise a Fleet 77%.
- **Trudniejsze I stopnia:** Discover Lost Outposts 53%, Explore Deep Space 50%, Found Research Outposts 48%.
- **II stopień:** najczęściej 6-29%. Odkrywane są późno, więc te liczby zaniżają ich prawdziwą łatwość.

### Ważne ograniczenie dla PAX
PAX zmienia **27 z 40 celów publicznych i 18 z 40 sekretnych**. Dla nich powyższe szanse nie obowiązują, więc bot nauczy się ich z własnych partii. Z JSON zostaje ogólna wiedza: tempo, ekonomia, rola walki i sekretów.

### Test odporności na zmianę zasad
Model statystyczny dostał ogólne dane gracza bez VP i miał wskazać zwycięzcę partii TE.

| Uczony na | Cechy ogólne | Same nazwy frakcji |
|---|---|---|
| Partiach bez TE | 41,4% | 20,6% |
| Partiach z TE | 43,8% | 23,9% |
| Losowe zgadywanie | 16,7% | 16,7% |

Wniosek: wiedza ogólna przetrwała duży dodatek, a wiedza o nazwach szybko się zestarzała. Przykład: Nekro 21,4% -> 15,6% wygranych, Letnev 9,0% -> 14,5%.
Korelacja szans zdobycia celów przed TE i po TE wyniosła 0,99.
Test używał stanów końcowych, więc mierzy odporność, a nie siłę bota.

### Jak zdobyć dane ze środka partii
1. Zachować obecny plik. Zawiera 594 trwające standardowe partie na 6 osób.
2. Pobierać nowy eksport co 1-2 dni i zapisywać z datą **poza repo**. Obecny plik leży w `data.local/asyncti4/` (git ignoruje cały ten katalog).
3. Po zakończeniu partii połączyć wcześniejsze stany z wynikiem po `asyncGameID`.
4. Kończy się ok. 550 standardowych partii miesięcznie, więc po 2-3 miesiącach powstanie wartościowy zbiór.

### Prywatność
Plik zawiera nazwy i ID z Discorda. Program przygotowujący dane usuwa je na początku, a do nauki trafia tylko wersja bez nich.

---

## 5. Źródło danych 2: raport „Features of a Good Slice”

Autor: Alessio i Mecatol West Group, 14.08.2026, 40 stron, plik z Twojego Google Drive.
Źródłem też jest AsyncTI4. Z 22 642 partii autor wybrał 4742 standardowe partie TE na 6 osób, a 265 partii z bohaterem Creuss wykluczył z dalszych analiz.

### Najważniejsze wyniki (poziom losowy 16,67%)

| Cecha mapy | Wynik |
|---|---|
| Nieliczne systemy wyraźnie najlepsze | Emelpar, systemy z entropic scar, Garbozia |
| Mgławica na drodze do Mecatola | ok. -3,3 do -3,4 punktu proc. |
| Pole asteroid lub szczelina nad domem | -1,7 i -2,1 punktu proc. |
| Entropic scar | +0,9 do +2,2 punktu proc. |
| Czysta droga do Mecatola z planetami | 17,4% wygranych |
| Droga z anomalią ograniczającą ruch | 15,4% wygranych |
| Tunele w wycinku: 0 / 1 / 2 lub więcej | 17,68% / 16,45% / 15,64% |
| Więcej planet blisko domu | do ok. 19,4% przy 5 planetach w najbliższych systemach |
| Co najmniej 4 planety tej samej cechy | wyraźnie lepiej |
| Bogactwo | liczy się dopiero ok. 2 punkty ponad średnią stołu |
| Udział wpływów w ekonomii | najlepiej 60-80% |
| Specjalizacje technologiczne | słaby sygnał, niewielki plus dla zielonej |

### Ile mapa naprawdę znaczy

| Model | Trafienie zwycięzcy |
|---|---|
| Losowo | 16,67% |
| Sama mapa | 21,28% |
| Sama frakcja | 23,26% |
| Mapa i frakcja | 24,81% |

**O wyniku decyduje głównie gra, a nie start.**

### Jak tego użyjemy
- **Metoda:** raport używa modelu conditional logit, w którym szanse sześciu graczy sumują się do 100%. To pierwsza wersja naszej oceny.
- **Wartość planet i systemów:** słaba wskazówka startowa, którą symulacja może przebić.
- **Wybór wycinka mapy:** bezpośrednio, jeśli dodamy draft.
- **Plan otwarcia:** droga do Mecatola, obrona tuneli, kolejność zajmowania planet.
- Nie używamy raportu do ruchów w trakcie rundy, bo ich nie bada.
- Wyniki dotyczą gry na Discordzie, gdzie gracze mają dużo czasu na myślenie.

---

## 6. Inne projekty i badania

| Źródło | Co pokazuje | Co bierzemy |
|---|---|---|
| Dwa projekty TI4 na GitHubie (Godot i przeglądarka) | Boty z ręcznymi punktami za ruch. Drugi przejrzany częściowo | To poziom `greedy`, punkt odniesienia |
| SearchBot, Diplomacy, 7 graczy | Kilka planów na gracza, symulacja 2-3 faz, ocena. Top 2% ludzi | Główny wzorzec planowania |
| Diplodocus | Uczenie z „kotwicą” w grze ludzi, 1. i 3. miejsce w rankingu turnieju z 62 ludźmi | Wzorzec uczenia |
| DORA | Bot uczony tylko na sobie grał najwyżej przeciętnie wśród botów wzorowanych na ludziach | Sama gra bot-bot nie wystarczy |
| Portfolio RHEA | Ewolucja na gotowych skryptach zamiast surowych ruchów | Ulepszanie całych planów |
| RHEA a MCTS | RHEA mocniej cierpi przy złym modelu rywala | Nie polegamy na samej RHEA |
| Gumbel AlphaZero | Lepsze decyzje przy małej liczbie symulacji | Podział czasu między plany |
| Planowanie o stałej głębokości | Zwykłe MCTS słabe przy ogromnej liczbie ruchów | Rezygnacja z klasycznego MCTS |
| AlphaZe** | Losowanie ukrytych kart to dobry początek, ale nie wystarcza na najlepszych | Najpierw losowanie, potem model rywala |
| Terraforming Mars (TAG) | MCTS wygrywa 75% z botem patrzącym o 1 ruch, 2 graczy | Symulacja się opłaca |
| Race for the Galaxy | Mała sieć, ponad 30 tys. partii z samą sobą, osobna sieć zgadująca ruchy rywali | Skala i rodzaj naszej sieci |
| Negocjacje DeepMind | Zdrajcy wygrywali prawie 3 razy częściej, dopóki inni ich nie karali | Pamięć umów i sankcje |
| ti4calc | Monte Carlo, bo wyjątki TI4 komplikują dokładny rachunek | Dokładny rachunek tylko dla zwykłych walk |
| Drzewa a sieci | Przy ok. 10 tys. przykładów drzewa biją sieci na danych tabelarycznych | Najpierw prosty model |
| Magic: The Gathering | 55% trafnych przewidywań ludzkich wyborów wśród nieznanych kart | Opis właściwości kart zamiast ID |
| OpenAI Five | Douczanie po zmianach gry średnio co dwa tygodnie | Douczanie po reworku, czasem pełne uczenie |
| HexMachina, Catan | Kod bota rozwijany z pomocą LLM wygrał 54% z najsilniejszym ręcznym botem | LLM jako pomoc przy ulepszaniu bota |
| SPIN-Bench | LLM-y słabną przy długim planowaniu i wielu stanach | LLM nie wybiera ruchów |

---

## 7. Budowa bota

```text
                 stan widoczny dla bota
                          |
        +-----------------+------------------+
        |                                    |
  Model rywali                        Fakty o pozycji
  (cele, karty, plany)        (zasięg, walka, ekonomia)
        |                                    |
        +-----------------+------------------+
                          |
            OCENA: szansa wygranej każdego
                          |
   Strategia  <----->  Taktyka  ----->  Plan rundy  ----->  ruch
   (droga do VP)    (wycenione akcje)   (symulacje)          |
                          |                              log uzasadnienia
              Interakcje: handel, agenda, reakcje
```

Taktyka zgłasza do góry **wycenione propozycje**, więc strategia nie planuje niczego, czego flota nie potrafi zrobić.

### 7.1 Ocena pozycji
- **Pytanie:** jaką szansę wygranej ma każdy gracz?
- **Wynik:** liczby sumujące się do 100%. Tej samej miary używa atak, handel i głosowanie.
- **Wejście:**
  - VP, próg zwycięstwa i runda,
  - szansa zdobycia każdego odkrytego celu i własnych sekretów w kolejnych punktowaniach,
  - kolejność inicjatywy i karty strategii,
  - zasoby, wpływy, dobra, towary, żetony,
  - technologie i ich brakujące wymagania,
  - siła i położenie flot, stocznie, mechy,
  - zagrożenie domu, Mecatola i kluczowych planet,
  - karty, relikty, liderzy, notki i prawa,
  - aktywny zestaw zasad.
- **Wersja 1:** conditional logit. Prosty i łatwy do wyjaśnienia.
- **Wersja 2:** gradient boosting, czyli wiele małych drzew decyzyjnych.
- **Wersja 3:** mała sieć MLP uczona na partiach botów.
- **Zasada:** karta jest opisana kosztem, typem, działaniem i dodatkiem. Przerobiona karta zachowuje oficjalne ID, więc samo ID by myliło.

### 7.2 Walka
- **Łańcuch Markowa:** dokładna szansa i oczekiwane straty w zwykłych walkach. Przy ustalonej kolejności strat stan walki to liczba trafień po obu stronach.
- **Monte Carlo:** walki z nietypowymi zdolnościami. Bazą jest `src/core/combat_odds.py`.
- Bot porównuje kilka kolejności strat, odwrót, Sustain Damage i ochronę transportu.
- **Kontrola:** zgodność z prawdziwymi walkami rozegranymi w silniku.

### 7.3 Ekonomia
- **Programowanie dynamiczne (DP):** które planety wyczerpać i co wyprodukować.
- Uwzględnia cele, do których trzeba zachować zasoby, limity produkcji, floty i pojemności.

### 7.4 Ruch i zagrożenia
- **Dijkstra / BFS:** jedna mapa zasięgu dla wszystkich celów naraz.
- Zasady ruchu pozostają w `core/`. Bot ich nie kopiuje.
- Z tej samej mapy wynika, kto może zaatakować dany system i jaką siłą.

### 7.5 Strategia
- **Beam search** po drogach do zwycięstwa, od bieżącej rundy do końca gry.
- Bot trzyma 3-5 dróg, żeby nowy cel nie zniszczył całego planu.
- Osobna ścieżka dla sekretów: które trzymać, kiedy zdobyć, kiedy dobrać nowe.
- Wynik: technologie, karta strategii, podział żetonów, systemy do zdobycia i obrony.

### 7.6 Taktyka
- 10-30 gotowych akcji, np. „zajmij X tą flotą, szansa 78%, ryzyko kontrataku 20%”.
- Dobór floty: przeszukiwanie rozsądnych zestawów i najmniejsza flota o wystarczającej szansie.
- Wymagana szansa zależy od stawki: zwykła planeta, VP, dom czy zatrzymanie lidera.

### 7.7 Plan rundy
1. **Beam search** układa akcje w 20-40 planów.
2. **Mutacje z Portfolio RHEA** zmieniają cel, flotę lub kolejność.
3. **Gumbel / sequential halving** szybko odrzuca słabe plany i daje czas lepszym.
4. **Determinizacja:** kilka możliwych układów ukrytych kart. Plan ma być dobry średnio, a nie w jednym.
5. Symulacja w prawdziwym silniku do najbliższego punktowania, potem ocena.
6. Przy kluczowych decyzjach **regret matching** między planami moimi i rywali, a **double oracle** dokłada najlepszą odpowiedź.

Krok 6 jest ważny, bo w SearchBot wersja bez odpowiedzi rywali dobrze ogrywała przewidywalnych przeciwników, ale przegrywała z wersją, która te odpowiedzi uwzględniała.

### 7.8 Model rywali
- Z jawnych działań zgaduje sekrety, cele, następną akcję i zamiar ataku.
- Początek: proste zasady i losowanie możliwych kart. Później model uczony na zapisach partii.
- Nie ufa obietnicom ślepo. Bierze pod uwagę historię gracza.

### 7.9 Handel, agendy i reakcje
- **Handel:** symulacja z umową i bez niej. **Nash bargaining** szuka umowy dobrej dla obu stron, z karą za wzmacnianie lidera.
- **Zaufanie:** złamana umowa podnosi cenę kolejnych i obniża wiarę w obietnice. Zemsta ma limit.
- **Agenda:** zmiana szansy wygranej przy każdym wyniku, cena głosów, obietnice, blokowanie lidera.
- **Reakcje i karty:** porównanie „zagrać teraz” z „zatrzymać na ważniejszy moment”.

### 7.10 Pamięć i uzasadnienia
- Plan przechodzi między decyzjami: aktywacja, ruch, walka, inwazja, produkcja.
- Gdy zdarzy się coś nieoczekiwanego, bot przelicza plan zamiast trzymać się starego.
- Log: wybrany plan, szanse, najlepsza odrzucona opcja i powód.
- Po wczytaniu gry bot potrafi odtworzyć plan ze stanu i własnej historii.

### 7.11 LLM
- Rozumienie czatu, negocjacje i styl wypowiedzi.
- Podsuwanie pomysłów na plan. Każdy przechodzi przez symulację.
- Analiza przegranych partii podczas rozwoju bota.
- Może być lokalny lub zewnętrzny. Przy awarii bot używa gotowych tekstów i gra dalej.
- Do zewnętrznego modelu trafia tylko to, co widzi bot, bez danych osobowych.

---

## 8. Słownik algorytmów

| Nazwa | Po ludzku |
|---|---|
| Conditional logit | Prosta formuła dzieląca 100% szans między graczy |
| Gradient boosting | Wiele małych drzew decyzyjnych poprawiających się nawzajem |
| MLP | Mała sieć neuronowa dla danych liczbowych |
| TD learning | Nauka z tego, jak zmieniała się ocena w trakcie partii |
| Expert iteration | Szybki bot uczy się od wolnego i dokładnego |
| Beam search | Wiele planów, z których na każdym kroku zostają najlepsze |
| Portfolio RHEA | Ulepszanie planu małymi zmianami gotowych elementów |
| Gumbel / sequential halving | Więcej czasu dla obiecujących planów |
| Determinizacja | Losowanie możliwych ukrytych kart |
| Regret matching | Szukanie wyboru, którego będziemy najmniej żałować |
| Double oracle | Dokładanie najlepszej odpowiedzi na plany rywali |
| Łańcuch Markowa | Dokładne szanse w walce krok po kroku |
| Monte Carlo | Wiele losowych prób i średni wynik |
| Programowanie dynamiczne | Najlepszy wydatek bez sprawdzania wszystkiego od nowa |
| Dijkstra | Najkrótsza dozwolona droga |
| Nash bargaining | Uczciwy podział zysku z umowy |

### Czego nie używamy jako głównej metody
- **Klasyczne MCTS / ISMCTS:** za mało symulacji przy tak wielu ruchach i graczach.
- **Sama RHEA:** zbyt zależna od trafnego przewidywania rywali.
- **Czysty AlphaZero od zera:** za drogi przy szybkości silnika i bez kontaktu z ludzką grą.
- **LLM jako gracz:** słaby w długim planowaniu i trudny do sprawdzenia.
- **OR-Tools:** na razie zbędne, bo DP powinno wystarczyć dla płatności i produkcji.

---

## 9. Etapy

Moduł zostaje w bocie tylko, gdy poprawia wynik w arenie.

| Etap | Zakres | Warunek przejścia |
|---|---|---|
| **1. Szybkość silnika** | Bezpieczny cache hooków, jedna mapa zasięgu, potem koszt ruchu | Lista ruchów poniżej 50 ms w typowej sytuacji, identyczne wyniki |
| **2. Dane** | Czyszczenie JSON, usunięcie danych osobowych, oznaczenie zasad, łączenie kolejnych eksportów | Powtarzalny zbiór i raport jakości |
| **3. Pamięć i wiele rdzeni** | Plan między decyzjami, log uzasadnień, jedna decyzja na wielu rdzeniach, myślenie w cudzych turach | Cała akcja taktyczna prowadzona jako jeden plan |
| **4. Ocena, wersja 1** | Conditional logit, potem drzewa | Lepsza niż samo „kto ma więcej VP” na nowych partiach |
| **5. Walka i ekonomia** | Łańcuch Markowa, Monte Carlo, DP | Zgodność z silnikiem, płatności nie gorsze niż obecny automat |
| **6. Strategia i taktyka** | Drogi do VP, sekrety, wycenione akcje | Wyraźnie wygrywa z `greedy` |
| **7. Plan rundy** | Beam search, mutacje, symulacje, odpowiedzi rywali | Wygrywa z wersją z etapu 6 |
| **8. Interakcje** | Reakcje, karty, agendy, handel, zaufanie, model rywali | Żaden moduł nie pogarsza wyniku, razem go poprawiają |
| **9. Uczenie** | Partie botów, sieć, pula przeciwników | Sieć wygrywa z modelem bez sieci na obu zestawach zasad |
| **10. Poziomy i osobowości** | EASY / NORMAL / HARD, style gry, przełącznik czasu | HARD > NORMAL > EASY w arenie |
| **11. Czat i LLM** | Negocjacje tekstowe, styl, awaryjne teksty | Gra działa także bez LLM |

**Pierwsza mocna wersja** powstaje po etapie 7, jeszcze bez sieci neuronowej.

### Uwaga do etapu 1
Dzisiejszy cache rozpoznaje stan po adresie w pamięci, a generator tworzy stany tymczasowe. Samo włączenie cache może więc czasem dać zły wynik. Trzeba go najpierw zabezpieczyć i porównać z wolną wersją na wielu pozycjach.

---

## 10. Uczenie

### Przebieg

| Krok | Co się dzieje | Czas (szac.) |
|---|---|---|
| U1 | Model startowy z AsyncTI4 | minuty |
| U2 | Ok. 30 tys. szybkich partii botów | 1,5-3 dni ciągłej pracy po etapie 1 |
| U3 | Nauka małej sieci metodą TD | od kilkunastu minut do kilku godzin |
| U4 | Wolny bot rozwiązuje trudne pozycje, szybki się od niego uczy | noce pracy w tle |
| U5 | Kolejne rundy przeciw puli starszych wersji i stylów | 1-3 tygodnie w tle |

Bez przyspieszenia silnika sam krok U2 trwałby ok. miesiąca (szac.). Uczenie można przerywać i wznawiać.
TI4 jest bardziej złożone niż Race for the Galaxy, więc 30 tys. partii może nie wystarczyć.

### Mieszanka partii na start

| Zasady | Udział |
|---|---|
| PAX | 60% |
| Oficjalne TI4 (podstawka, PoK, Codexy, TE) | 40% |

Są tylko te dwie wersje gry, więc bot nie uczy się innych połączeń dodatków. Proporcję poprawimy, jeśli arena pokaże, że w jednej z nich gra słabiej.

**Decyzja 2026-12-05:** żadnych mieszanych przebiegów. Każda partia i każdy przebieg areny/benchu jest w całości oficjalny albo w całości PAX (`--content official|pax`). Udział 60/40 oznacza tylko, ile osobnych przebiegów każdego rodzaju puszczamy przy nauce.

**Na potem (2026-12-05, do decyzji):** bot nauczony na PAX zagra gorzej na oficjalnych zasadach i odwrotnie, więc
każdy tryb dostanie **osobny model albo osobne wagi**, a gra wczyta te właściwe dla swojego trybu. Na start uczymy
**tylko jeden tryb**. Który, jeszcze nie wiadomo: użytkownik skłania się ku PAX, bo w niego chce grać.
Uwaga: uczenie na PAX ma sens dopiero po zamrożeniu PAX 1.1 (etap 9). Do tego czasu karty PAX się zmieniają,
a oficjalne zasady są już stabilne. Decyzję podejmujemy przy starcie etapu 9.

Główna liczba graczy to 6, z mniejszym udziałem partii 3-5 osobowych.

### Ochrona przed dziwną grą
- Pula starszych wersji i różnych osobowości, nie tylko własna kopia.
- Dane z AsyncTI4 jako punkt odniesienia.
- Partie z ludźmi w aplikacji, które mają pełny zapis ruchów. To dane, których nie ma w AsyncTI4.

### Po zmianie kart

| Zmiana | Co robimy |
|---|---|
| Same liczby | Zwykle nic, symulacja liczy nowe wartości. Kontrola w arenie |
| Rework frakcji lub technologii | Douczenie: godziny do 1-2 dni (szac.) |
| Duży dodatek | Pełne uczenie od nowa |
| Inny sposób wygrywania | Osobny model |

### Wyłączenie PAX
Bot działa także na oficjalnych zasadach. Planowanie, walka i płatności korzystają z zasad bieżącej gry, a sieć widzi w nauce oba zestawy. Jeśli jedna sieć będzie słabsza w oryginale, zrobimy dwie i gra wybierze właściwą.

---

## 11. Jak sprawdzamy jakość

### Arena
- 1 nowy bot przeciw 5 starszym. Równy poziom to **16,7%** wygranych.
- Te same mapy, frakcje i ziarna losowe, z rotacją miejsc.
- Po 400 partiach niepewność wynosi ok. 4 punkty proc. Małe ulepszenia wymagają więcej partii.
- Wyniki osobno dla oficjalnych zasad i PAX, a także dla frakcji.
- Porównujemy boty o tym samym limicie czasu.

### Zestaw trudnych pozycji
- Możesz wygrać w tej rundzie.
- Musisz zatrzymać lidera.
- Nie możesz oddać systemu domowego.
- Lepiej zachować zasoby na cel niż produkować.
- Opłaca się odwrót.
- Trzeba odrzucić korzystną umowę, bo daje wygraną rywalowi.

### Porównanie z ludźmi
- Długość partii, tempo VP, liczba sekretów i udział walk zestawione z AsyncTI4.
- Dla PAX porównujemy tylko ogólny przebieg, bo cele są inne.
- Partie z Tobą: dziwny ruch trafia razem z uzasadnieniem do zestawu trudnych pozycji.

### Uczciwość
- Test, że zmiana ukrytych kart rywala nie zmienia decyzji bota przy tym samym ziarnie.
- Test, że boty nie przekazują sobie ukrytych informacji.

---

## 12. Poziomy i osobowości

| Poziom | Jak gra |
|---|---|
| EASY | Krótki plan, mniej symulacji, zawsze dotrzymuje słowa |
| NORMAL | Plan rundy i podstawowe odpowiedzi rywali |
| HARD | Pełne planowanie, model rywali, blef i handel |

Słabszy bot myśli płycej, ale nie wykonuje losowo głupich ruchów.

Osobowości (agresywna, obronna, ekspansywna, dyplomatyczna, technologiczna, zrównoważona) zmieniają ryzyko, ceny w handlu, skłonność do zdrady i preferowane drogi do VP. Nie zmieniają zasad ani wiedzy bota.

---

## 13. Ryzyka

| Ryzyko | Odpowiedź |
|---|---|
| Silnik nadal za wolny | Uproszczony model rundy, regularnie sprawdzany z prawdziwym silnikiem |
| Ocena nagradza złe rzeczy | Trudne pozycje, log uzasadnień, arena |
| Bot wygrywa tylko z botami | Pula stylów, dane ludzi, partie z Tobą |
| Dane AsyncTI4 wprowadzają w błąd | Tylko oznaczone zasady, podział według czasu, ostrożność przy przyczynach |
| Sieć nie poprawia gry | Zostaje prostszy model |
| 4 boty razem grają przeciw człowiekowi | Kontrola celów ataków i handlu w partiach mieszanych |
| Rework psuje bota | Opis właściwości kart, douczanie, wersje zestawu |
| Zbyt długie czekanie | Liczenie w cudzych turach, wcześniejsze kończenie, przełącznik czasu |

---

## 14. Pierwsze zadania

1. Zaktualizować `docs/bot/PLAN.md` i `docs/rules/R65.md`: nowe decyzje, koniec odłożenia prac nad botem, limity czasu.
2. Przyspieszyć silnik (etap 1).
3. Przygotować dane z JSON i pierwszy model oceny (etapy 2 i 4).
4. Dodać pamięć planu i log uzasadnień (etap 3).
5. Dalej według tabeli etapów.

**Po Twojej stronie już teraz:** pobieraj nowy eksport co 1-2 dni, zapisuj z datą poza repo i nie nadpisuj obecnego pliku.

---

## 15. Źródła

### Pliki
- `data.local/asyncti4/statistics.json`: eksport AsyncTI4, 27 524 partie.
- „Features of a Good Slice”, Alessio i Mecatol West Group, 2026-08-14: https://drive.google.com/file/d/1XLoiEPAO4Dfis0w1YsTONAU6Fsg_sYUo/view

### Planowanie i uczenie
- SearchBot: https://arxiv.org/abs/2010.02923
- Diplodocus: https://arxiv.org/abs/2210.05492 *
- DORA: https://arxiv.org/abs/2110.02924 (fragmenty)
- Portfolio RHEA: https://arxiv.org/abs/2104.10429
- RHEA a MCTS przy złym modelu rywala: https://arxiv.org/abs/2006.08659 *
- Gumbel AlphaZero: https://iclr.cc/virtual/2022/poster/6418 *
- Planowanie o stałej głębokości: https://arxiv.org/abs/2012.12186 *
- AlphaZe**: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10213697/ (fragmenty)
- Drzewa a sieci: https://arxiv.org/abs/2207.08815 *
- Uogólnianie na nieznane karty: https://arxiv.org/abs/2407.05879 *
- OpenAI Five: https://arxiv.org/abs/1912.06680 *

### Gry planszowe i negocjacje
- Terraforming Mars w TAG: https://rdgain.github.io/assets/pdf/papers/gaina2021terraforming.pdf (fragmenty)
- Race for the Galaxy i Dominion: https://gametek.substack.com/p/big-brain-small-phone-ai-for-dominion (opis twórców, nie niezależny test)
- Negocjacje i zdrady: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9726752/ (fragmenty)
- HexMachina: https://arxiv.org/abs/2506.04651 *
- SPIN-Bench: https://arxiv.org/abs/2503.12349 (fragmenty)

### Projekty TI4
- https://github.com/nrkovacs/TI4
- https://github.com/Nathan-Culver/twilight-imperium-4
- https://github.com/pgsandstrom/ti4calc

\* Znane tylko ze streszczenia. Przed wdrożeniem metody trzeba przeczytać całość.
