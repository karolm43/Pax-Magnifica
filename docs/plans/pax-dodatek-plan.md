# Plan 1: dodatek PAX (Absol + Black Spectrum)

Data: 2026-12-02. Ten plan realizujemy **przed** planem bota ([[bot-ti4-plan]]).

Skróty: **O** = karta oficjalna, **A** = Absol, **B** = Black Spectrum, **-** = karta nie wchodzi do gry.

---

## 1. Co ma powstać

Przy tworzeniu gry wybierasz **jedną z dwóch** wersji:

| Wersja | Zawartość |
|---|---|
| **Oficjalna** | Podstawka, Prophecy of Kings, Codexy i Thunder's Edge |
| **PAX** | Oficjalna + agendy i [[pax-karty#Political Secret\|Political Secret]] z Absol, reszta z Black Spectrum, relikty według Twojej listy |

Gracz nie włącza pojedynczych modów ani pakietów. Dzisiejsze osobne przełączniki Absol i Black Spectrum znikają z ustawień.
Wybory w pliku [[pax-karty]] służą tylko do ustalenia raz, co wchodzi do PAX.

Wszystkie karty PAX mają działać automatycznie: okna, wybory, koszty, kości i wpisy w Activity. Bez ręcznego rozliczania.
Wyłączenie PAX przywraca oficjalną grę bez żadnych śladów.

### Zakres

| Pakiet | Źródło | Unikalne pozycje |
|---|---|---|
| Cele publiczne (31) i sekretne (21) | Black Spectrum | 52 |
| Technologie, w tym 11 ulepszeń jednostek | Black Spectrum | 47 |
| Mechy | Black Spectrum | 8 |
| Liderzy | Black Spectrum | 22 |
| Przełomy | Black Spectrum | 3 |
| Notki | Black Spectrum | 15 |
| Karty akcji | Black Spectrum | 11 (14 kart w talii) |
| Eksploracja | Black Spectrum | 3 (8 kart w talii) |
| Plot (Firmament / Obsidian) | Black Spectrum | 5 |
| Agendy | Absol | 57 (60 kart w talii) |
| [[pax-karty#Political Secret\|Political Secret]] | Absol | 1 |
| Relikty | Mieszane | według rozdziału 3 |
| **Razem** | | **224 + relikty** |

10 osobnych tekstów Alliance to przypomnienia zdolności dowódców, a nie karty - nie liczą się do pozycji (R67 §67.2).

**Poza zakresem:** agendy Black Spectrum, technologie i mechy Absol, Discordant Stars (4 technologie i 4 jednostki BSP dotyczą tylko tych frakcji), 4 monumenty BSP.

### To głównie podmiany istniejących kart
Z 224 pozycji **217 podmienia kartę oficjalną**. Bez oficjalnego odpowiednika o tej samej nazwie jest 7 agend Absol:
[[pax-karty#Affimation of Divine Right|Affirmation of Divine Right]], [[pax-karty#Discretionary Spending|Discretionary Spending]], [[pax-karty#Emergency Session (x4)|Emergency Session]], [[pax-karty#Hyperlane Development Program|Hyperlane Development Program]],
[[pax-karty#Pax Magnifica, Bellum Gloriosum|Pax Magnifica Bellum Gloriosum]], [[pax-karty#Preservation of Historical Sites|Preservation of Historical Sites]], [[pax-karty#Term Limits|Term Limits]]. Nowe są też 4 dodatkowe relikty Absol.

| Skala zmiany względem karty oficjalnej | Black Spectrum | Absol (agendy + [[pax-karty#Political Secret\|Political Secret]]) |
|---|---|---|
| Tylko liczby | 12 | 0 |
| Tekst oficjalny prawie cały zostaje, dochodzi warunek lub efekt | 69 | 14 |
| Część tekstu zmieniona | 37 | 28 |
| Tekst w większości nowy | 48 | 9 |
| Bez oficjalnego odpowiednika | 0 | 7 |

Podział 1.1 policzono z porównania tekstów oficjalnych z tekstami Black Spectrum 1.1 na 166 kartach BS z rozdziałów 4-7 (bez 10 przypomnień Alliance): „tylko liczby” = ten sam tekst po zamianie liczb na `#`, „prawie cały tekst” = co najmniej 80% słów wersji oficjalnej zostaje w kolejności, „część zmieniona” = dopasowanie słów co najmniej 45%, reszta = „w większości nowy”. Absol bez zmian względem 1.0. Podział jest przybliżony: mała zmiana tekstu może nadal wymagać nowej mechaniki.

**Zasada kodowania:** nie piszemy kart od zera. Bierzemy działanie oficjalnej karty, wydzielamy wspólną część i zmieniamy tylko różnicę.

---

## 2. Decyzje ogólne

W kolumnie „Wybór” jest moja propozycja. Zmień ją, jeśli chcesz inaczej.

| Nr  | Pytanie                                                          | Możliwości                                                                                                                                                                                         | Wybór            |
| --- | ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- |
| D1  | **[[pax-karty#Support for the Throne\|Support for the Throne]]** | **O:** od razu 1 VP. **B:** żetony dopiero po kroku punktowania, pierwszy gracz dostaje 2 VP, a wzajemna wymiana nie działa                                                                        | B                |
| D2  | **[[pax-karty#Shard of the Throne\|Shard of the Throne]]**       | **O:** jedna karta. **A:** trzy karty, każda 1 VP i +2 głosy. Trzy karty mogą skrócić grę                                                                                                          | A, 3 kopie domyślnie, liczba 1-3 w lobby (2026-12-05) |
| D3  | **Trudniejsze cele BSP**                                         | **Całe B**, albo wybór karta po karcie w rozdziale 4                                                                                                                                               | Całe B           |
| D4  | **Próg zwycięstwa**                                              | 10 VP albo inny. Cele BSP są trudniejsze, więc gra może potrwać dłużej                                                                                                                             | 10 VP            |
| D5  | **Talia Absol**                                                  | Pełne 60 kart albo bez wskazanych (rozdział 8)                                                                                                                                                     | Pełna            |
| D6  | **Karta Special Session (B)**                                    | Nie ma jej w zwykłej talii BSP (140 kart), jest tylko w wersji z Discordant Stars                                                                                                                  | to nie dajmy     |
| D7  | **[[pax-karty#Confusing Legal Text\|Confusing Legal Text]] (B)** | Karta używa pojęć „dissenter” i „proponent” z agend BSP, a my gramy agendami Absol. Propozycja: proponent = najwięcej głosów na wynik, który przeszedł, dissenter = najwięcej głosów na inny wynik | jak w propozycji |
| D8  | **Wygląd kart**                                                  | Czytelny tekst na karcie od razu, grafiki dodatków później                                                                                                                                         | tekst            |
| D9  | **Nazwa i wersja**                                               | „PAX 1.0”. Późniejsze zmiany idą do PAX 1.1 albo 2.0, żeby stare zapisy działały                                                                                                                   | PAX 1.0 → 1.1 (rozdz. 14) |
| D10 | **Black Spectrum Beta 0.1**                                      | Całość oprócz agend i reliktów, plus nowe karty; albo tylko wybrane karty; albo zostać przy 1.0                                                                                                    | całość bez agend i reliktów, plus nowe karty (2026-12-16) |
| D11 | **Zapisy PAX 1.0**                                               | Wczytywać dalej albo odrzucać z czytelnym błędem                                                                                                                                                    | odrzucamy (2026-12-16) |

### Potwierdzone
- **Decyzje 2026-12-05 (użytkownik):**
  - Relikty: Absol przed BSP, potem oficjalne, plus 4 relikty tylko z Absol. Wybory w [[pax-karty]] rozdz. 3 są już poprawione.
  - Shard of the Throne: tekst Absol, domyślnie 3 kopie, liczbę 1-3 ustawia się w lobby (mniej kopii = wolniejsza gra).
  - Menu: znika 8 przełączników wariantów z Ustawień. Zostaje tylko PAX: kafel „Dodatki (DLC)” w menu startowym jako ustawienie domyślne, przełącznik przy zakładaniu gry, plakietka PAX w lobby i w grze. W trakcie partii PAX się nie zmienia.
  - Stare zapisy z dawnymi wariantami (`absol_*`, `bsp_*`) nie są obsługiwane: wczytanie kończy się czytelnym błędem.
  - Boty grają i uczą się zarówno na PAX, jak i bez niego (arena i bench mają przełącznik PAX).
  - Karta zmieniona przez PAX ma w rogu małą ikonę PAX (własne SVG, 3 warianty do wyboru). Rozwinięcie nazwy:
    „Pact of Amended eXpansions” (podtytuł na kaflu DLC).
- **[[pax-karty#Overrule|Overrule]] (B):** warunek „co najmniej 2 VP więcej niż każdy inny gracz” jest prawidłowy. To celowe osłabienie bardzo mocnej karty (potwierdził użytkownik, 2026-12-02). Kodujemy dokładnie tak, jak jest w tekście.

### Do potwierdzenia w źródle, zanim zakodujemy
- **[[pax-karty#Malevolency (obsidian)|Malevolency]] (B):** w tekście jest uszkodzony znak (`_x0003_`).
- **Zasady i wyjaśnienia autorów:** repo AsyncTI4 ma teksty kart, ale nie ma pełnego dokumentu zasad Black Spectrum. Dla Absol podaje folder: https://drive.google.com/drive/folders/1OV4zr3wcbXQROkv6cOvnO6H_8AvpIL8H

### Aktualność danych (sprawdzone 2026-12-02)
Porównanie `assets/data` z repo AsyncTI4 (wersja `f8499042a6` z 2026-12-02):

| Zestaw | Wynik |
|---|---|
| Black Spectrum | Wszystkie wpisy identyczne. Dane w repo zmieniane ostatnio 23-24.07.2026 |
| Absol: agendy, relikty, [[pax-karty#Political Secret\|Political Secret]] | Wszystkie wpisy identyczne |
| Absol: technologie (poza PAX) | 7 wpisów ma nowsze teksty. Realna zmiana działania: [[pax-karty#Spec Ops II (sol)\|Spec Ops II]] wraca do systemu domowego, a nie do stoczni |

Niczego nie trzeba aktualizować, żeby zacząć PAX.

**Gotowy kod do wzorowania się:** kod bota AsyncTI4 (kopia z 27.11.2026) odwołuje się do kilkudziesięciu kart Absol. Dla Black Spectrum nie znalazłem odwołań do kart, więc są tam najpewniej tylko teksty i liczby.

---

## 3-8. Karty i wybory: osobny plik

Pełne **angielskie teksty** wszystkich kart i miejsca na wybór są w pliku **[[pax-karty]]** (ten sam folder).
Wersja oficjalna stoi obok wersji z dodatku. Gdy plan odsyła do rozdziałów 3-8, chodzi o rozdziały tamtego pliku.

| Rozdział | Zawartość                                                       | Propozycja                                                                                      |
| -------- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| 3        | Relikty: Official, Absol, Black Spectrum                        | Absol nad black spectrum jeśli jest, jeśli nie to black spectrum potem base i dodatkowe z absol |
| 4        | Cele publiczne i sekretne                                       | B                                                                                               |
| 5        | Technologie                                                     | B                                                                                               |
| 6        | Liderzy, mechy, przełomy, Plot                                  | B                                                                                               |
| 7        | Notki, karty akcji, eksploracja                                 | B                                                                                               |
| 8        | [[pax-karty#Political Secret\|Political Secret]] i agendy Absol | A                                                                                               |

Uwagi:
- [[pax-karty#Hyperlane Development Program|Hyperlane Development Program]] **nie** wymaga hyperlane'ów na planszy.
- [[pax-karty#Plenary Orbital|Plenary Orbital]] i [[pax-karty#Tyrant's Lament|Tyrant's Lament]] to nowe jednostki, więc kodujemy je na końcu.
- Propozycja reliktów daje talię 27 kart, oficjalna ma 23. [[pax-karty#Shard of the Throne|Shard of the Throne]] w wersji Absol: domyślnie +2 kopie (29 kart), liczba kopii 1-3 do ustawienia w lobby.
- W danych nie ma zmian samych zdolności frakcyjnych (np. Pillage). Trzeba potwierdzić u autorów, czy to komplet. - nie ma i nie będzie
- Przy kodowaniu obowiązuje pełny tekst z `assets/data`, a nie streszczenia z planów.

<!-- spis-kart -->
### Spis kart (kliknij nazwę)

**[[pax-karty#3. Relikty|3. Relikty]]**

- **Relikty z kilkoma wersjami:** [[pax-karty#Heart of Ixth|Heart of Ixth]] · [[pax-karty#Lightrail Ordnance|Lightrail Ordnance]] · [[pax-karty#Nano-Forge|Nano-Forge]] · [[pax-karty#Scepter of Emelpar|Scepter of Emelpar]] · [[pax-karty#Stellar Converter|Stellar Converter]] · [[pax-karty#The Crown of Thalnos|The Crown of Thalnos]] · [[pax-karty#The Prophet's Tears|The Prophet's Tears]] · [[pax-karty#Dominus Orb|Dominus Orb]] · [[pax-karty#Dynamis Core|Dynamis Core]] · [[pax-karty#JR-XS455-O|JR-XS455-O]] · [[pax-karty#Maw of Worlds|Maw of Worlds]] · [[pax-karty#Shard of the Throne|Shard of the Throne]] · [[pax-karty#The Codex|The Codex]] · [[pax-karty#The Crown of Emphidia|The Crown of Emphidia]] · [[pax-karty#The Obsidian|The Obsidian]] · [[pax-karty#The Quantumcore|The Quantumcore]]
- **Dodatkowe relikty tylko z Absol:** [[pax-karty#Luxarch Treatise|Luxarch Treatise]] · [[pax-karty#Plenary Orbital|Plenary Orbital]] · [[pax-karty#The Syncretone|The Syncretone]] · [[pax-karty#Tyrant's Lament|Tyrant's Lament]]
- **Relikty tylko oficjalne:** [[pax-karty#Book of Latvinia|Book of Latvinia]] · [[pax-karty#Circlet of the Void|Circlet of the Void]] · [[pax-karty#Metali Void Armaments|Metali Void Armaments]] · [[pax-karty#Metali Void Shielding|Metali Void Shielding]] · [[pax-karty#Neuraloop|Neuraloop]] · [[pax-karty#The Silver Flame|The Silver Flame]] · [[pax-karty#The Triad|The Triad]]

**[[pax-karty#4. Cele Black Spectrum|4. Cele Black Spectrum]]**

- **Publiczne, I stopień:** [[pax-karty#Amass Wealth|Amass Wealth]] · [[pax-karty#Build Defenses|Build Defenses]] · [[pax-karty#Develop Weaponry|Develop Weaponry]] · [[pax-karty#Diversify Research|Diversify Research]] · [[pax-karty#Engineer a Marvel|Engineer a Marvel]] · [[pax-karty#Erect a Monument|Erect a Monument]] · [[pax-karty#Expand Borders|Expand Borders]] · [[pax-karty#Explore Deep Space|Explore Deep Space]] · [[pax-karty#Improve Infrastructure|Improve Infrastructure]] · [[pax-karty#Intimidate Council|Intimidate Council]] · [[pax-karty#Lead from the Front|Lead from the Front]] · [[pax-karty#Make History|Make History]] · [[pax-karty#Negotiate Trade Routes|Negotiate Trade Routes]] · [[pax-karty#Populate the Outer Rim|Populate the Outer Rim]] · [[pax-karty#Raise a Fleet|Raise a Fleet]] · [[pax-karty#Sway the Council|Sway the Council]]
- **Publiczne, II stopień:** [[pax-karty#Become a Legend|Become a Legend]] · [[pax-karty#Centralize Galactic Trade|Centralize Galactic Trade]] · [[pax-karty#Command an Armada|Command an Armada]] · [[pax-karty#Construct Massive Cities|Construct Massive Cities]] · [[pax-karty#Control the Borderlands|Control the Borderlands]] · [[pax-karty#Found a Golden Age|Found a Golden Age]] · [[pax-karty#Galvanize the People|Galvanize the People]] · [[pax-karty#Hold Vast Reserves|Hold Vast Reserves]] · [[pax-karty#Manipulate Galactic Law|Manipulate Galactic Law]] · [[pax-karty#Master the Sciences|Master the Sciences]] · [[pax-karty#Patrol Vast Territories|Patrol Vast Territories]] · [[pax-karty#Protect the Border|Protect the Border]] · [[pax-karty#Reclaim Ancient Monuments|Reclaim Ancient Monuments]] · [[pax-karty#Revolutionize Warfare|Revolutionize Warfare]] · [[pax-karty#Subdue the Galaxy|Subdue the Galaxy]]
- **Sekretne:** [[pax-karty#Adapt New Strategies|Adapt New Strategies]] · [[pax-karty#Become the Gatekeeper|Become the Gatekeeper]] · [[pax-karty#Brave the Void|Brave the Void]] · [[pax-karty#Demonstrate Your Power|Demonstrate Your Power]] · [[pax-karty#Destroy Heretical Works|Destroy Heretical Works]] · [[pax-karty#Dictate Policy|Dictate Policy]] · [[pax-karty#Establish Hegemony|Establish Hegemony]] · [[pax-karty#Form a Spy Network|Form a Spy Network]] · [[pax-karty#Foster Cohesion|Foster Cohesion]] · [[pax-karty#Fuel the War Machine|Fuel the War Machine]] · [[pax-karty#Gather a Mighty Fleet|Gather a Mighty Fleet]] · [[pax-karty#Hoard Raw Materials|Hoard Raw Materials]] · [[pax-karty#Learn the Secrets of the Cosmos|Learn the Secrets of the Cosmos]] · [[pax-karty#Master the Laws of Physics|Master the Laws of Physics]] · [[pax-karty#Mechanize The Military|Mechanize The Military]] · [[pax-karty#Produce en Masse|Produce en Masse]] · [[pax-karty#Seize an Icon|Seize an Icon]] · [[pax-karty#Spark a Rebellion|Spark a Rebellion]] · [[pax-karty#Strengthen Bonds|Strengthen Bonds]] · [[pax-karty#Threaten Enemies|Threaten Enemies]] · [[pax-karty#Unveil Flagship|Unveil Flagship]]

**[[pax-karty#5. Technologie Black Spectrum|5. Technologie Black Spectrum]]**

- **Ogólne:** [[pax-karty#Antimass Deflectors|Antimass Deflectors]] · [[pax-karty#Assault Cannon|Assault Cannon]] · [[pax-karty#Dacxive Animators|Dacxive Animators]] · [[pax-karty#Duranium Armor|Duranium Armor]] · [[pax-karty#Fleet Logistics|Fleet Logistics]] · [[pax-karty#Graviton Laser System|Graviton Laser System]] · [[pax-karty#Gravity Drive|Gravity Drive]] · [[pax-karty#Hyper Metabolism|Hyper Metabolism]] · [[pax-karty#Infantry II|Infantry II]] · [[pax-karty#Integrated Economy|Integrated Economy]] · [[pax-karty#Light/Wave Deflector|Light/Wave Deflector]] · [[pax-karty#Magen Defense Grid|Magen Defense Grid]] · [[pax-karty#Neural Motivator|Neural Motivator]] · [[pax-karty#Plasma Scoring|Plasma Scoring]] · [[pax-karty#Predictive Intelligence|Predictive Intelligence]] · [[pax-karty#Psychoarchaeology|Psychoarchaeology]] · [[pax-karty#Sarween Tools|Sarween Tools]] · [[pax-karty#Scanlink Drone Network|Scanlink Drone Network]] · [[pax-karty#Self-Assembly Routines|Self-Assembly Routines]] · [[pax-karty#Sling Relay|Sling Relay]] · [[pax-karty#Space Dock II|Space Dock II]] · [[pax-karty#Transit Diodes|Transit Diodes]] · [[pax-karty#X-89 Bacterial Weapon|X-89 Bacterial Weapon]]
- **Frakcyjne:** [[pax-karty#Bioplasmosis (arborec)|Bioplasmosis (arborec)]] · [[pax-karty#Letani Warrior II (arborec)|Letani Warrior II (arborec)]] · [[pax-karty#Aerie Hololattice (argent)|Aerie Hololattice (argent)]] · [[pax-karty#4X41C "Helios" V2 (bastion)|4X41C "Helios" V2 (bastion)]] · [[pax-karty#Dimensional Tear II (cabal)|Dimensional Tear II (cabal)]] · [[pax-karty#Dimensional Splicer (ghost)|Dimensional Splicer (ghost)]] · [[pax-karty#Production Biomes (hacan)|Production Biomes (hacan)]] · [[pax-karty#E-Res Siphons (jolnar)|E-Res Siphons (jolnar)]] · [[pax-karty#Spatial Conduit Cylinders (jolnar)|Spatial Conduit Cylinders (jolnar)]] · [[pax-karty#Inheritance Systems (l1z1x)|Inheritance Systems (l1z1x)]] · [[pax-karty#Super-Dreadnought II (l1z1x)|Super-Dreadnought II (l1z1x)]] · [[pax-karty#L4 Disruptors (letnev)|L4 Disruptors (letnev)]] · [[pax-karty#Crimson Legionnaire II (mahact)|Crimson Legionnaire II (mahact)]] · [[pax-karty#Magmus Reactor (muaat)|Magmus Reactor (muaat)]] · [[pax-karty#Prototype War Sun II (muaat)|Prototype War Sun II (muaat)]] · [[pax-karty#Floating Factory II (saar)|Floating Factory II (saar)]] · [[pax-karty#Valkyrie Particle Weave (sardakk)|Valkyrie Particle Weave (sardakk)]] · [[pax-karty#Advanced Carrier II (sol)|Advanced Carrier II (sol)]] · [[pax-karty#Spec Ops II (sol)|Spec Ops II (sol)]] · [[pax-karty#Hegemonic Trade Policy (winnu)|Hegemonic Trade Policy (winnu)]] · [[pax-karty#Lazax Gate Folding (winnu)|Lazax Gate Folding (winnu)]] · [[pax-karty#Instinct Training (xxcha)|Instinct Training (xxcha)]] · [[pax-karty#Impulse Core (yin)|Impulse Core (yin)]] · [[pax-karty#Yin Spinner (yin)|Yin Spinner (yin)]]

**[[pax-karty#6. Liderzy, mechy, przełomy i karty Plot (Black Spectrum)|6. Liderzy, mechy, przełomy i karty Plot (Black Spectrum)]]**

- **Liderzy:** [[pax-karty#Dirzuga Rophal (arborec commander)|Dirzuga Rophal (arborec commander)]] · [[pax-karty#Trrakan Aun Zulok (argent commander)|Trrakan Aun Zulok (argent commander)]] · [[pax-karty#Emissary Taivra (ghost agent)|Emissary Taivra (ghost agent)]] · [[pax-karty#Sai Seravus (ghost commander)|Sai Seravus (ghost commander)]] · [[pax-karty#I48S (l1z1x agent)|I48S (l1z1x agent)]] · [[pax-karty#2RAM (l1z1x commander)|2RAM (l1z1x commander)]] · [[pax-karty#Viscount Unlenn (letnev agent)|Viscount Unlenn (letnev agent)]] · [[pax-karty#Rear Admiral Farran (letnev commander)|Rear Admiral Farran (letnev commander)]] · [[pax-karty#Darktalon Treilla (letnev hero)|Darktalon Treilla (letnev hero)]] · [[pax-karty#Suffi An (mentak agent)|Suffi An (mentak agent)]] · [[pax-karty#S'ula Mentarion (mentak commander)|S'ula Mentarion (mentak commander)]] · [[pax-karty#Ipswitch, Loose Cannon (mentak hero)|Ipswitch, Loose Cannon (mentak hero)]] · [[pax-karty#Magmus (muaat commander)|Magmus (muaat commander)]] · [[pax-karty#T'ro (sardakk agent)|T'ro (sardakk agent)]] · [[pax-karty#Sh'val, Harbinger (sardakk hero)|Sh'val, Harbinger (sardakk hero)]] · [[pax-karty#Evelyn DeLouis (sol agent)|Evelyn DeLouis (sol agent)]] · [[pax-karty#Claire Gibson (sol commander)|Claire Gibson (sol commander)]] · [[pax-karty#Rickar Rickani (winnu commander)|Rickar Rickani (winnu commander)]] · [[pax-karty#Mathis Mathinus (winnu hero)|Mathis Mathinus (winnu hero)]] · [[pax-karty#Ggrocuto Rinn (xxcha agent)|Ggrocuto Rinn (xxcha agent)]] · [[pax-karty#Elder Qanoj (xxcha commander)|Elder Qanoj (xxcha commander)]] · [[pax-karty#Dannel of the Tenth (yin hero)|Dannel of the Tenth (yin hero)]]
- **Mechy:** [[pax-karty#Letani Behemoth (arborec)|Letani Behemoth (arborec)]] · [[pax-karty#Viper EX-23 (firmament)|Viper EX-23 (firmament)]] · [[pax-karty#Moll Terminus (mentak)|Moll Terminus (mentak)]] · [[pax-karty#Ember Colossus (muaat)|Ember Colossus (muaat)]] · [[pax-karty#Viper Hollow (obsidian)|Viper Hollow (obsidian)]] · [[pax-karty#Valkyrie Exoskeleton (sardakk)|Valkyrie Exoskeleton (sardakk)]] · [[pax-karty#Reclaimer (winnu)|Reclaimer (winnu)]] · [[pax-karty#Moyin's Ashes (yin)|Moyin's Ashes (yin)]]
- **Przełomy:** [[pax-karty#The Sowing (firmament)|The Sowing (firmament)]] · [[pax-karty#The Reaping (obsidian)|The Reaping (obsidian)]] · [[pax-karty#Archon's Gift (xxcha)|Archon's Gift (xxcha)]]
- **Plot (Firmament / Obsidian):** [[pax-karty#Seethe|Seethe]] · [[pax-karty#Assail|Assail]] · [[pax-karty#Enervate|Enervate]] · [[pax-karty#Siphon|Siphon]] · [[pax-karty#Extract|Extract]]

**[[pax-karty#7. Notki, karty akcji i eksploracja|7. Notki, karty akcji i eksploracja]]**

- **Notki Black Spectrum:** [[pax-karty#Antivirus (nekro)|Antivirus (nekro)]] · [[pax-karty#Creuss Iff (ghost)|Creuss Iff (ghost)]] · [[pax-karty#Fires of the Gashlai (muaat)|Fires of the Gashlai (muaat)]] · [[pax-karty#Gift of Prescience (naalu)|Gift of Prescience (naalu)]] · [[pax-karty#Malevolency (obsidian)|Malevolency (obsidian)]] · [[pax-karty#Military Support (sol)|Military Support (sol)]] · [[pax-karty#Political Favor (xxcha)|Political Favor (xxcha)]] · [[pax-karty#Promise of Protection (mentak)|Promise of Protection (mentak)]] · [[pax-karty#Ragh's Call (saar)|Ragh's Call (saar)]] · [[pax-karty#Spy Net (yssaril)|Spy Net (yssaril)]] · [[pax-karty#Strike Wing Ambuscade (argent)|Strike Wing Ambuscade (argent)]] · [[pax-karty#Support for the Throne|Support for the Throne]] · [[pax-karty#Tekklar Legion (sardakk)|Tekklar Legion (sardakk)]] · [[pax-karty#Trade Convoys (hacan)|Trade Convoys (hacan)]] · [[pax-karty#War Funding (letnev)|War Funding (letnev)]]
- **Alliance: osobna wersja dla 10 frakcji:** [[pax-karty#Arborec Alliance|Arborec Alliance]] · [[pax-karty#Argent Alliance|Argent Alliance]] · [[pax-karty#Creuss Alliance|Creuss Alliance]] · [[pax-karty#L1Z1X Alliance|L1Z1X Alliance]] · [[pax-karty#Letnev Alliance|Letnev Alliance]] · [[pax-karty#Mentak Alliance|Mentak Alliance]] · [[pax-karty#Muaat Alliance|Muaat Alliance]] · [[pax-karty#Sol Alliance|Sol Alliance]] · [[pax-karty#Winnu Alliance|Winnu Alliance]] · [[pax-karty#Xxcha Alliance|Xxcha Alliance]]
- **Karty akcji Black Spectrum:** [[pax-karty#Ancient Burial Sites|Ancient Burial Sites]] · [[pax-karty#Bribery|Bribery]] · [[pax-karty#Confusing Legal Text|Confusing Legal Text]] · [[pax-karty#Construction Rider|Construction Rider]] · [[pax-karty#Direct Hit (x4)|Direct Hit (x4)]] · [[pax-karty#Ghost Squad|Ghost Squad]] · [[pax-karty#Hack Election|Hack Election]] · [[pax-karty#Lucky Shot|Lucky Shot]] · [[pax-karty#Overrule|Overrule]] · [[pax-karty#Salvage|Salvage]] · [[pax-karty#Tactical Bombardment|Tactical Bombardment]]
- **Eksploracja Black Spectrum:** [[pax-karty#Abandoned Warehouses (x4)|Abandoned Warehouses (x4)]] · [[pax-karty#Demilitarized Zone|Demilitarized Zone]] · [[pax-karty#Freelancers (x3)|Freelancers (x3)]]

**[[pax-karty#8. Agendy Absol i Political Secret|8. Agendy Absol i Political Secret]]**

- **Political Secret:** [[pax-karty#Political Secret|Political Secret]]
- **Agendy:** [[pax-karty#Affimation of Divine Right|Affimation of Divine Right]] · [[pax-karty#Anti-Intellectual Revolution|Anti-Intellectual Revolution]] · [[pax-karty#Archived Secret|Archived Secret]] · [[pax-karty#Armed Forces Standardization|Armed Forces Standardization]] · [[pax-karty#Arms Reduction|Arms Reduction]] · [[pax-karty#Articles of War|Articles of War]] · [[pax-karty#Checks and Balances|Checks and Balances]] · [[pax-karty#Clandestine Operations|Clandestine Operations]] · [[pax-karty#Classified Document Leak|Classified Document Leak]] · [[pax-karty#Colonial Redistribution|Colonial Redistribution]] · [[pax-karty#Committee Formation|Committee Formation]] · [[pax-karty#Compensated Disarmament|Compensated Disarmament]] · [[pax-karty#Conventions of War|Conventions of War]] · [[pax-karty#Covert Legislation|Covert Legislation]] · [[pax-karty#Discretionary Spending|Discretionary Spending]] · [[pax-karty#Economic Equality|Economic Equality]] · [[pax-karty#Emergency Session (x4)|Emergency Session (x4)]] · [[pax-karty#Enforced Travel Ban|Enforced Travel Ban]] · [[pax-karty#Executive Sanctions|Executive Sanctions]] · [[pax-karty#Fleet Regulations|Fleet Regulations]] · [[pax-karty#Galactic Crisis Pact|Galactic Crisis Pact]] · [[pax-karty#Homeland Defense Act|Homeland Defense Act]] · [[pax-karty#Hyperlane Development Program|Hyperlane Development Program]] · [[pax-karty#Imperial Arbiter|Imperial Arbiter]] · [[pax-karty#Incentive Program|Incentive Program]] · [[pax-karty#Ixthian Artifact|Ixthian Artifact]] · [[pax-karty#Judicial Abolishment|Judicial Abolishment]] · [[pax-karty#Minister of Antiquities|Minister of Antiquities]] · [[pax-karty#Minister of Commerce|Minister of Commerce]] · [[pax-karty#Minister of Exploration|Minister of Exploration]] · [[pax-karty#Minister of Industry|Minister of Industry]] · [[pax-karty#Minister of Peace|Minister of Peace]] · [[pax-karty#Minister of Policy|Minister of Policy]] · [[pax-karty#Minister of Sciences|Minister of Sciences]] · [[pax-karty#Minister of War|Minister of War]] · [[pax-karty#Miscount Disclosed|Miscount Disclosed]] · [[pax-karty#Mutiny|Mutiny]] · [[pax-karty#New Constitution|New Constitution]] · [[pax-karty#Nexus Sovereignty|Nexus Sovereignty]] · [[pax-karty#Pax Magnifica, Bellum Gloriosum|Pax Magnifica, Bellum Gloriosum]] · [[pax-karty#Political Censure|Political Censure]] · [[pax-karty#Preservation of Historical Sites|Preservation of Historical Sites]] · [[pax-karty#Prophecy of Ixth|Prophecy of Ixth]] · [[pax-karty#Public Execution|Public Execution]] · [[pax-karty#Publicize Weapon Schematics|Publicize Weapon Schematics]] · [[pax-karty#Rearmament Agreement|Rearmament Agreement]] · [[pax-karty#Regulated Conscription|Regulated Conscription]] · [[pax-karty#Representative Government|Representative Government]] · [[pax-karty#Research Grant Allocation|Research Grant Allocation]] · [[pax-karty#Search Warrant|Search Warrant]] · [[pax-karty#Seed of an Empire|Seed of an Empire]] · [[pax-karty#Shared Research|Shared Research]] · [[pax-karty#Swords to Plowshares|Swords to Plowshares]] · [[pax-karty#Term Limits|Term Limits]] · [[pax-karty#Unconventional Measures|Unconventional Measures]] · [[pax-karty#Wormhole Reconstruction|Wormhole Reconstruction]] · [[pax-karty#Wormhole Research|Wormhole Research]]
<!-- /spis-kart -->

---

## 9. Znane problemy do naprawy

1. **Błąd notek Alliance.** Black Spectrum ma 10 wersji, po jednej dla frakcji, ale wszystkie wskazują tę samą kartę `<kolor>_an`. Nasz kod bierze pierwszą i każda notka staje się „[[pax-karty#Arborec Alliance|Arborec Alliance]]”. Wersja ma zależeć od frakcji właściciela notki.
2. **Konflikt talii reliktów.** `absol_relics` i `bsp_cards` nie mogą działać razem. Potrzebna jest własna talia PAX.
3. **Konflikt [[pax-karty#Political Secret|Political Secret]].** Zmieniają go oba dodatki. W PAX wygrywa Absol.
4. **Brak działania kart.** Moduły podmieniają dziś tylko teksty i liczby, a oficjalne działanie wyłączają w całości. Trzeba umożliwić wersji PAX użycie oficjalnego działania i dopisanie samej różnicy.
5. **Skład PAX karta po karcie.** Dziś moduł podmienia całe kategorie. Trzeba dodać stałą listę kart PAX, żeby Twoje wybory z [[pax-karty]] działały. To konfiguracja zestawu, a nie opcja dla gracza.

---

## 10. Etapy wdrożenia

Każdy etap to osobne tickety. Kolejny zaczynamy po spełnieniu warunku.

### P0. Źródła i decyzje
- Dane kart są aktualne (rozdział 2). Zostaje znaleźć wyjaśnienia autorów do niejasnych kart.
- Zapisać zasady i niejasności w `docs/rules/`. Brak źródła = pytanie do Ciebie.
- **Warunek:** decyzje z rozdziałów 2-8 zamknięte, lista niejasności pusta albo opisana.

### P1. Fundament PAX
- Jeden wybór przy tworzeniu gry: „Oficjalna” albo „PAX”. Usunięcie osobnych przełączników modów.
- Jeden zestaw PAX ze stałą listą kart, własna talia reliktów, wersja zestawu w zapisie gry.
- Naprawa Alliance i [[pax-karty#Political Secret|Political Secret]].
- Możliwość użycia oficjalnego działania karty i dopisania samej różnicy.
- Karty „tylko liczby” (12) jako pierwszy test całego mechanizmu.
- Raport pokrycia: które karty PAX działają, a które nie. Karta niezakodowana jest wyraźnie oznaczona.
- Miejsca w kodzie: `assets/config/variants.json`, `src/core/variants.py`, `docs/WARIANTY.md`.
- **Warunek:** przełączanie zestawów działa, a oficjalna gra jest identyczna jak przed zmianą.

### P2. Wspólne mechaniki
Budujemy je raz, bo używa ich wiele kart:

| Mechanika | Kto jej używa |
|---|---|
| Przechwytywanie własnych i cudzych jednostek | [[pax-karty#Infantry II\|Infantry II]] i odmiany, [[pax-karty#Self-Assembly Routines\|Self-Assembly]], [[pax-karty#Salvage\|Salvage]], [[pax-karty#Seethe\|Seethe]] |
| „Zdobyta planeta jest gotowa, jeśli masz dość piechoty” | [[pax-karty#Infantry II\|Infantry II]] i odmiany |
| „Stocznia liczy się jak system domowy” | [[pax-karty#Space Dock II\|Space Dock II]] i odmiany |
| „Kto oddał najwięcej głosów” na dany wynik | Większość agend Absol |
| Wyczerpanie karty strategii przez agendę | Wiele agend Absol |
| Żetony kontroli na prawach i ich wydawanie | Prawa Absol |
| Zdolność drugorzędna bez żetonu | Ministrowie Absol |
| Przekazywanie notek w kolejności głosów | Agendy Absol |

- **Warunek:** każda mechanika ma własne testy, a karty jej tylko używają.

### P3. Cele (52)
- Nowe progi, warunki i płatności, podgląd postępu celu.
- **Warunek:** każdy cel ma test „spełniony”, „prawie spełniony” i „niespełniony”.

### P4. Technologie (47) i mechy (8)
- Najpierw ogólne, potem frakcyjne.
- **Warunek:** działają w ruchu, walce, inwazji i produkcji.

### P5. Liderzy (22), przełomy (3), notki (25), Plot (5)
- Frakcja po frakcji, żeby każdą dało się sprawdzić w całości.
- **Warunek:** scenariusz gry dla każdej zmienionej frakcji.

### P6. Karty akcji, eksploracja i relikty
- [[pax-karty#Plenary Orbital|Plenary Orbital]] i [[pax-karty#Tyrant's Lament|Tyrant's Lament]] na końcu.

### P7. Agendy Absol (57) i Political Secret
- Kolejność: proste dyrektywy, ministrowie, prawa z żetonami, zmiany głosowania, dwie duże karty.
- **Warunek:** każdy wynik każdej agendy ma test.

### P8. Wygląd
- Plakietka dodatku, czytelny tekst, podgląd „co się zmieniło względem oryginału”.
- Grafiki później, jeśli będą dostępne.

### P9. Test całości i zamrożenie PAX 1.0
- Losowe partie 3-6 osób na PAX i na oficjalnych zasadach.
- Kilka partii z ludźmi.
- **Warunek:** żadna karta PAX nie wymaga ręcznego rozliczania, a partie kończą się bez błędów.
- Po zamrożeniu zestawu zaczyna się budowa bota, a potem sprawdzanie balansu według [[pax-balans-plan]].

---

## 11. Definicja gotowej karty

1. Zasada i źródło zapisane w `docs/rules/`.
2. Działanie zakodowane dla wersji dodatku, oficjalna wersja nietknięta.
3. Okno lub przycisk pojawia się graczowi automatycznie.
4. Wpis w Activity.
5. Ruch dostępny przez ten sam system, z którego korzysta bot.
6. Test karty z PAX i test tej samej karty bez PAX.

### Połączenia, które trzeba sprawdzić osobno
- [[pax-karty#Dictate Policy|Dictate Policy]] (B) z prawami Absol.
- [[pax-karty#Articles of War|Articles of War]] (A) z mechami B.
- [[pax-karty#Anti-Intellectual Revolution|Anti-Intellectual Revolution]] (A) z nowymi wymaganiami technologii B.
- [[pax-karty#Minister of Industry|Minister of Industry]] (A) ze stoczniami B.
- [[pax-karty#Publicize Weapon Schematics|Publicize Weapon Schematics]] (A) z ulepszeniami B.
- Karty akcji B zmieniające głosy z liczeniem „najwięcej głosów” w Absol.
- [[pax-karty#Support for the Throne|Support for the Throne]] (B) z utratą VP przez agendy Absol.

---

## 12. Ryzyka

| Ryzyko | Co robimy |
|---|---|
| Dane różnią się od aktualnych zasad dodatku | P0 przed kodowaniem |
| Zmiana psuje oficjalną grę | Test każdej karty z PAX i bez PAX |
| Gra za długa przez trudniejsze cele | Pomiar w P9, wtedy ewentualna zmiana D4 |
| Za dużo VP z reliktów i agend | Pomiar w P9, w pierwszej kolejności D2 |
| Zmiana karty w trakcie zapisanej gry | Wersje zestawu: 1.0, 1.1, 2.0 |

**Rozmiar prac:** nie podaję liczby dni, bo trzeba najpierw zamknąć P0 i potwierdzić podział na karty proste i nowe mechaniki. To nadal duży projekt, ale 95 z 224 pozycji to same liczby albo dodatek do prawie niezmienionego tekstu oficjalnego, więc wykorzystamy dużo istniejącego kodu.

---

## 13. Co zrobić teraz

1. Przejrzyj rozdział 2 (decyzje D1-D9).
2. W pliku [[pax-karty]] wybierz relikty (rozdział 3).
3. W pozostałych rozdziałach tego pliku zmień tylko wyjątki.
4. Przy okazji rozmowy z autorami Black Spectrum zapytaj o pytania z rozdziału 4 planu [[pax-balans-plan]].
5. Przełącz agenta na `orchestrator` i wskaż ten plik.

---

## 14. PAX 1.1 - Black Spectrum Beta 0.1 (2026-12-16)

Decyzja użytkownika 2026-12-16 (U1): PAX bierze całą aktualizację Black Spectrum Beta 0.1 (arkusz z 10.12.2026)
poza agendami i reliktami, razem z nowymi kartami. Wersja zestawu to `pax-1.1`; zapisy `pax-1.0` są odrzucane
(D9-D11). Pełne teksty obok siebie (Official / Black Spectrum 1.0 / Black Spectrum 1.1) są w [[pax-karty]].
Kolejność: blok PAX 1.1 idzie przed testami całej gry (`docs/tickets/QUEUE.md` krok 9a).

### Zmienione karty

| Karta | BS 1.0 | BS 1.1 | Co się zmienia | Ticket |
|---|---|---|---|---|
| [[pax-karty#Amass Wealth\|Amass Wealth]] | Spend 4 influence, 4 resources, and 4 trade goods. | Spend 5 influence, 5 resources, and 5 trade goods. | liczby: 4 -> 5 | T-0647 |
| [[pax-karty#Build Defenses\|Build Defenses]] | (nie ma w 1.0) | more structures outside of your home system than each of 2 of your neighbors | nowa karta; nowy warunek (U4, P22) | T-0650 |
| [[pax-karty#Engineer a Marvel\|Engineer a Marvel]] | flagship or a war sun adjacent to Mecatol Rex or another player's home system | more flagships and war suns near Mecatol Rex / other players' homes than each of 2 of your neighbors | nowy warunek: porównanie z 2 sąsiadami (U4, P21) | T-0649 |
| [[pax-karty#Erect a Monument\|Erect a Monument]] | Spend 10 resources. | Spend 12 resources. | liczby: 10 -> 12 | T-0647 |
| [[pax-karty#Improve Infrastructure\|Improve Infrastructure]] | (nie ma w 1.0) | structures in 3 systems other than your home system | nowa karta; liczy systemy, nie planety (U5, P23) | T-0650 |
| [[pax-karty#Intimidate Council\|Intimidate Council]] | ships in 2 non-Fracture systems adjacent to Mecatol Rex | ships in 3 non-Fracture systems adjacent to Mecatol Rex | liczba 2 -> 3 (autor nazywa to „a test”) | T-0647 |
| [[pax-karty#Lead from the Front\|Lead from the Front]] | spend a total of 4 tokens | spend a total of 5 tokens | liczba 4 -> 5 (autor nazywa to „a test”) | T-0647 |
| [[pax-karty#Make History\|Make History]] | 3 non-home systems with legendary planets or anomalies | dodatkowo: systemy bez jednostek innych graczy | nowy warunek (P20) | T-0649 |
| [[pax-karty#Negotiate Trade Routes\|Negotiate Trade Routes]] | Spend 7 trade goods. | Spend 8 trade goods. | liczby: 7 -> 8 | T-0647 |
| [[pax-karty#Populate the Outer Rim\|Populate the Outer Rim]] | 3 non-Fracture edge systems other than your home system, no other players' units | 4 non-Fracture edge systems, no other players' units, own home system counts | liczba 3 -> 4; własny system domowy się liczy (P20) | T-0649 |
| [[pax-karty#Raise a Fleet\|Raise a Fleet]] | 2+ non-fighter ships in 2 non-home systems and 5+ in 1 other non-home system | non-fighter ships in 3 systems other than your home system: 5+ in one, 2+ in each of the other two | nowa treść; decyzja 2026-12-16: wykluczony tylko własny system domowy | T-0647 |
| [[pax-karty#Sway the Council\|Sway the Council]] | Spend 10 influence. | Spend 12 influence. | liczby: 10 -> 12 | T-0647 |
| [[pax-karty#Become a Legend\|Become a Legend]] | 5 non-home systems with legendary planets or anomalies | dodatkowo: systemy bez jednostek innych graczy | nowy warunek (P20) | T-0649 |
| [[pax-karty#Centralize Galactic Trade\|Centralize Galactic Trade]] | Spend 14 trade goods. | Spend 15 trade goods. | liczby: 14 -> 15 | T-0647 |
| [[pax-karty#Construct Massive Cities\|Construct Massive Cities]] | (nie ma w 1.0) | more structures outside of your home system than the combined total of 2 of your neighbors | nowa karta; 2 sąsiadów z najniższymi wynikami (U4, P22) | T-0650 |
| [[pax-karty#Control the Borderlands\|Control the Borderlands]] | 5 non-Fracture edge systems other than your home system | 6 non-Fracture edge systems with no other players' units; own home system counts | liczba 5 -> 6; własny system domowy; brak jednostek innych graczy (P20) | T-0649 |
| [[pax-karty#Found a Golden Age\|Found a Golden Age]] | Spend 20 resources. | Spend 24 resources. | liczby: 20 -> 24 | T-0647 |
| [[pax-karty#Galvanize the People\|Galvanize the People]] | spend a total of 8 tokens | spend a total of 9 tokens | liczba 8 -> 9 | T-0647 |
| [[pax-karty#Hold Vast Reserves\|Hold Vast Reserves]] | Spend 9 influence, 9 resources, and 9 trade goods. | Spend 10 influence, 10 resources, and 10 trade goods. | liczby: 9 -> 10 | T-0647 |
| [[pax-karty#Manipulate Galactic Law\|Manipulate Galactic Law]] | Spend 20 influence. | Spend 24 influence. | liczby: 20 -> 24 | T-0647 |
| [[pax-karty#Protect the Border\|Protect the Border]] | (nie ma w 1.0) | structures in 5 systems other than your home system | nowa karta; liczy systemy, nie planety (U5, P23) | T-0650 |
| [[pax-karty#Revolutionize Warfare\|Revolutionize Warfare]] | Have more neighbors than each 2 of your neighbors. | Have more neighbors than each of 2 of your neighbors. | treść („each of 2”) | T-0647 |
| [[pax-karty#Destroy Heretical Works\|Destroy Heretical Works]] | (nie ma w 1.0) | purge 2 fragments and exhaust 1 planet with a matching trait | nowa karta; nowy warunek i płatność (P24) | T-0650 |
| [[pax-karty#Form a Spy Network\|Form a Spy Network]] | (nie ma w 1.0) | discard 5 action cards and have ships near Mecatol Rex / another home planet | nowa karta; nowy warunek (P24) | T-0650 |
| [[pax-karty#Produce en Masse\|Produce en Masse]] | (nie ma w 1.0) | PRODUCTION 9 in a single non-home system | nowa karta; liczba 9, system nie-domowy (P24) | T-0650 |
| [[pax-karty#Ancient Burial Sites\|Ancient Burial Sites]] | (nie ma w 1.0) | choose a planet trait; each player exhausts planets of that trait | nowa karta; nowy efekt (P4) | T-0652 |
| [[pax-karty#Hack Election\|Hack Election]] | switch votes between 2 other players | after another player casts votes, all their votes move to another outcome | nowa mechanika (P1) | T-0651 |
| [[pax-karty#Lucky Shot\|Lucky Shot]] | (nie ma w 1.0) | after Space Cannon Defense, each die destroys a unit with lower cost in or adjacent to the active system | nowa karta; nowa mechanika (U6, P3) | T-0652 |
| [[pax-karty#Overrule\|Overrule]] | Action: 2 VP lead, primary ability of any strategy card | after gaining a planet from another player, their strategy card: secondary (primary if home system) | nowa mechanika; zniesiony warunek 2 VP (U2, P2) | T-0651 |
| [[pax-karty#Salvage\|Salvage]] | Assign Hits step of space combat; capture ships destroyed during this step | Assign Hits step of a space combat; ships that are destroyed; 1 TG per captured non-fighter ship | treść | T-0647 |
| [[pax-karty#Tactical Bombardment\|Tactical Bombardment]] | Choose a system... | Choose 1 system... | treść („1 system”) | T-0647 |
| [[pax-karty#Antimass Deflectors\|Antimass Deflectors]] | asteroid fields; Space Cannon -1; retreat -2 | asteroid fields; retreat -1; reroll up to 2 attacker dice in an anomaly or wormhole | nowa mechanika (przerzut), usunięte Space Cannon -1, -2 -> -1 (P9) | T-0653 |
| [[pax-karty#Dacxive Animators\|Dacxive Animators]] | once per planet in an action | once per action; infantry from reinforcements | nowa treść (P8) | T-0653 |
| [[pax-karty#Integrated Economy\|Integrated Economy]] | 2 structures rule; ACTION: 1 strategy token | during your turn; ACTION: spend 2 resources to use PRODUCTION of 1 unit | nowa mechanika ACTION (P6) | T-0653 |
| [[pax-karty#Light/Wave Deflector\|Light/Wave Deflector]] | (nie ma w 1.0) | exhaust to pass through enemy ships; pay 1 resource per passed system to ready | nowa karta; nowa mechanika (P5) | T-0653 |
| [[pax-karty#Psychoarchaeology\|Psychoarchaeology]] | exhaust card + planet with a specialty; matching color; prerequisite limit | exhaust card and 1 planet; any technology; 1 matching specialty per prerequisite, minimum 1 | nowa treść (P7) | T-0653 |
| [[pax-karty#Super-Dreadnought II (l1z1x)\|Super-Dreadnought II (l1z1x)]] | name Super Dreadnought II | name Super-Dreadnought II | nazwa | T-0647 |
| [[pax-karty#Impulse Core (yin)\|Impulse Core (yin)]] | destroy up to 3 ships; infantry up to ships destroyed | destroy 1, 2, or 3 ships; 1 infantry for each ship destroyed | minimum 1 statek; 1 piechota za każdy zniszczony statek (P10) | T-0654 |
| [[pax-karty#Lazax Gate Folding (winnu)\|Lazax Gate Folding (winnu)]] | commit 2 (+1 without token), resolve an invasion | commit 1 (+1 without the custodians token); coexistence if able, otherwise invasion | nowa treść; koegzystencja (P11) | T-0654 |
| [[pax-karty#Valkyrie Particle Weave (sardakk)\|Valkyrie Particle Weave (sardakk)]] | After you committed at least 1 ground force... | When you commit 1 or more ground forces... up to 1 from each planet | treść; commit w tym samym kroku (P12) | T-0654 |
| [[pax-karty#Emissary Taivra (ghost agent)\|Emissary Taivra (ghost agent)]] | non-delta wormhole; choose per type present whether the active system has it | non-delta, non-epsilon; choose present alpha/beta/gamma types; ignore the active system's wormholes | nowa mechanika (P13) | T-0655 |
| [[pax-karty#Mathis Mathinus (winnu hero)\|Mathis Mathinus (winnu hero)]] | after you perform the secondary ability of a strategy card | after you perform the secondary of another player's strategy card during their strategic action | zawężony wyzwalacz (P15) | T-0655 |
| [[pax-karty#T'ro (sardakk agent)\|T'ro (sardakk agent)]] | place 2 infantry on a planet they control; if not, remove infantry equal to fleet pool tokens | exhaust to allow placing 2 infantry on 1 planet; if not, remove 1 infantry per fleet pool token | treść | T-0647 |
| [[pax-karty#Reclaimer (winnu)\|Reclaimer (winnu)]] | infantry instead if legendary or Mecatol Rex | infantry instead only if a legendary planet | usunięty Mecatol Rex (P16) | T-0654 |
| [[pax-karty#Archon's Gift (xxcha)\|Archon's Gift (xxcha)]] | secondary of that player's strategy card without a token | secondary abilities of that player's strategy cards without command tokens | liczba mnoga; każda karta strategii (P17) | T-0654 |
| [[pax-karty#Malevolency (obsidian)\|Malevolency (obsidian)]] | at the end of a tactical action | at the end of your tactical action | tylko własna akcja taktyczna (P19) | T-0655 |
| [[pax-karty#Support for the Throne\|Support for the Throne]] | token/VP clause; lose VPs equal to tokens | 1 token (2 if no other Support for the Throne has one); 1 VP per token; discard tokens on return | nowa treść (P18) | T-0655 |

### Decyzje (2026-12-16)

- **U1.** PAX bierze całą aktualizację Black Spectrum Beta 0.1 poza agendami i reliktami; zestaw `pax-1.1`;
  zapisy `pax-1.0` są odrzucane (T-0646). D9 jest zastąpione.
- **U2.** Nowy tekst Overrule wchodzi; decyzja z 2026-12-02 o warunku „2 VP przewagi” jest zastąpiona.
- **U3.** Confusing Legal Text zostaje z naszym tekstem D7 (Black Spectrum go nie zmieniło).
- **U4.** Cel, który porównuje cię z „each of 2 of your neighbors” albo z „the combined total of 2 of your
  neighbors”, nie może być spełniony przy mniej niż 2 sąsiadach. To potwierdza, jako decyzję użytkownika,
  dotychczasowe odczyty `[C]` dla Develop Weaponry, Revolutionize Warfare, Master the Sciences
  (`docs/rules_pax/C_objectives.md:118,277,326`; źródło `docs/tickets/T-0108-pax-public-objectives.md:53-54,116-117`).
- **U5.** Floating Factory (Saar) liczy się jako struktura w swoim systemie dla PAX Protect the Border i Improve
  Infrastructure (od teraz liczą systemy); oficjalny ruling `C_objectives/protect-the-border/3`,
  `improve-infrastructure/3` jest wycofany tylko w PAX.
- **U6.** Lucky Shot (PAX): porównaj wydrukowany koszt jednostki (fighter / infantry 0.5) z OSTATECZNYM wynikiem
  kości po modyfikatorach; struktury (bez kosztu) nie są celem; neutralne jednostki nie są „another player's units”.
- **P1** Hack Election: grywalna po tym, jak inny gracz odda głosy na agendzie (jedno okno na głosującego,
  istniejąca pauza `AGENDA_VOTES_CAST`); WSZYSTKIE głosy tego gracza na tej agendzie (w tym dodatkowe głosy)
  przechodzą na inny wynik do wyboru; dowolny wynik inny niż ten, na który głosował; kilka kopii może trafić
  tego samego gracza, ale talia ma jedną kopię, więc powtarzanie jest bezprzedmiotowe.
- **P2** Overrule: „that player” = poprzedni właściciel planety; jedna karta na zdobytą planetę, w dowolnym
  momencie, gdy planeta innego gracza staje się twoja; jeśli ten gracz ma 2 karty strategii, wybierz 1;
  wyczerpana karta działa i jej stan wyczerpania/gotowości się nie zmienia; drugorzędna: bez żetonu dowodzenia,
  wszystkie inne koszty i warunki nadal obowiązują; pierwszorzędna (planeta w systemie domowym tego gracza):
  sama pierwszorzędna, bez okna drugorzędnej dla innych (zachowuje dawne `/3`); niegrywalna, jeśli ten gracz
  nie ma karty strategii.
- **P3** Lucky Shot: jedna karta na każdy twój rzut obrony Space Cannon; każda kość tego rzutu wybiera najwyżej
  jeden cel (dowolną jednostkę innego gracza, nie-strukturę, w aktywnym systemie lub przylegającym, w tym siły
  lądowe) o koszcie niższym niż kość; jednostka jest niszczona bezpośrednio (SUSTAIN DAMAGE nie zapobiega;
  oficjalne `/2` rozszerzone na wszystkie jednostki); nigdy twoje własne jednostki (oficjalne `/1`).
- **P4** Ancient Burial Sites: cechy cultural, hazardous, industrial, łącznie z cechami z attachments; cecha,
  której nikt nie ma, może być wybrana (bez efektu); tylko kontrolowane planety; już wyczerpane planety zostają
  wyczerpane; to zwykłe wyczerpanie (bez efektów „when you exhaust to spend”).
- **P5** Light/Wave Deflector: „that movement” = jeden ruch twoich statków (krok Move Ships akcji taktycznej albo
  jeden ruch z karty lub zdolności); „those systems” = różne systemy ze statkami innych graczy, przez które twoje
  statki się poruszyły; przygotowanie kosztuje 1 zasób za taki system płacony normalną płatnością (planety i żetony
  handlowe), opcjonalne; przy 0 takich systemów przygotowuje się za darmo; oficjalne
  `C_technology/light-wave-deflector/1,2` i rulingi Argent / Yssaril nadal obowiązują.
- **P6** Integrated Economy: klauzula 1 tylko podczas twojej tury, „adjacent” = przylegające do twojego systemu
  domowego; ACTION wybiera dowolną twoją jednostkę mającą PRODUCTION (także PRODUCTION z hooka) i kosztuje
  2 zasoby normalną płatnością; ACTION w systemie domowym też dostaje klauzulę 1; to normalne użycie PRODUCTION
  (Sarween Tools działa).
- **P7** Psychoarchaeology: „1 planet” = dowolna gotowa planeta, którą kontrolujesz (bez specjalności);
  „minimum 1”: technologia bez prerekwizytów potrzebuje 1 pasującej specjalności; wyczerpane planety i planeta
  wyczerpana na tę zdolność nadal liczą swoje specjalności; wybrać można tylko wyczerpaną technologię.
- **P8** Dacxive Animators: raz na akcję łącznie (nie na planetę), jedno wyzwolenie na zdarzenie zniszczenia;
  piechota pochodzi z posiłków (brak, jeśli puste); można położyć na planecie, której nie kontrolujesz
  (zachowuje `/3`).
- **P9** Antimass Deflectors: klauzula odwrotu: tylko walka kosmiczna, -1; klauzula przerzutu: walka kosmiczna,
  ty jesteś obrońcą, po rzucie walki atakującego przeciw twoim statkom, system jest anomalią (według bieżącego
  stanu gry) albo zawiera dowolny wormhole (drukowany lub token, dowolny typ); wybierasz do 2 kości atakującego
  po ich zobaczeniu; tylko rzuty walki (nie ANTI-FIGHTER BARRAGE, `R_rerolls.md:16`); raz na wyczerpanie.
  PAX-owy Space Cannon -1 znika (oficjalne `/1` wycofane w PAX).
- **P10** Impulse Core: zniszcz co najmniej 1 i najwyżej 3 swoich krążowników/niszczycieli w jednym systemie;
  wszystkie trafienia idą do jednego przyległego systemu i jednego wybranego tam innego gracza; możesz
  wyprodukować 0..N piechoty za darmo z posiłków na planetach swojego systemu domowego (zachowuje odczyt `/4`,
  teraz „for each”); stare rulingi startu walki `/1,/2` wycofane.
- **P11** Lazax Gate Folding: koegzystencja jest „możliwa”, gdy Mecatol Rex kontroluje inny gracz (zasady
  koegzystencji TE); w przeciwnym razie piechota ląduje i rozstrzyga się inwazja; token Custodians nadal trzeba
  zdjąć (6 wpływu), zanim zatwierdzisz, gdy jest na Mecatol Rex; „own the custodians token” = trzymasz go;
  przy braku piechoty w posiłkach ACTION kładzie ile może.
- **P12** Valkyrie Particle Weave: dodatkowe siły lądowe są committowane w tym samym kroku Commit Ground Forces,
  opcjonalnie, do 1 z planety źródłowej.
- **P13** Emissary Taivra (decyzja użytkownika 2026-12-16): wyzwala się, gdy aktywny system ma co najmniej jeden
  wormhole, który nie jest ani delta, ani epsilon; wybieralne typy = obecne na planszy typy alpha, beta i gamma
  (delta i epsilon nie są nigdy oferowane); trzeba wybrać co najmniej 1 typ (0 jest niedozwolone); dla tej akcji
  taktycznej i dla każdego gracza własne wormhole aktywnego systemu są ignorowane dla wszystkich celów i system ma
  dokładnie po 1 wormhole każdego wybranego typu.
- **P14** T'ro: 2 piechoty pochodzą z posiłków i trafiają na JEDNĄ planetę; piechota nie ma limitu komponentów
  (zachowuje decyzję użytkownika 2026-12-12).
- **P15** Imperial Seal: tylko po wykonaniu drugorzędnej zdolności karty strategii INNEGO gracza podczas JEGO
  akcji strategicznej; sama pierwszorzędna, bez okna drugorzędnej; karta nie jest ponownie przygotowywana ani
  wyczerpywana.
- **P16** Reclaimer: „legendary planet” obejmuje planety uczynione legendarnymi (Nano-Forge, agenda); Mecatol Rex
  tylko wtedy, gdy jest legendarny.
- **P17** Archon's Gift: dotyczy każdej karty strategii tego gracza, za każdym razem, gdy jej akcja strategiczna
  jest rozstrzygana.
- **P18** Support for the Throne: „no other Support for the Throne has a token” liczy każdą kopię, także inne
  kopie w twoim własnym obszarze gry; punkty zwycięstwa są ciągłe (1 za żeton), więc odrzucenie żetonów je usuwa.
- **P19** Malevolency: tylko na końcu TWOJEJ akcji taktycznej (dawne `/4` wycofane).
- **P20** „do not contain other players' units” (Make History, Become a Legend, Control the Borderlands, Populate
  the Outer Rim) — dowolna jednostka innego gracza w systemie dyskwalifikuje system (statki, siły lądowe,
  struktury, jednostki koegzystujące); neutralne jednostki zgodnie z istniejącym
  `C_objectives/populate-the-outer-rim/3`. Control the Borderlands i Populate the Outer Rim: własny system domowy
  teraz się liczy.
- **P21** Engineer a Marvel: dla każdego gracza licz jego flagowce + war suny w systemach przylegających do
  Mecatol Rex albo do systemu domowego innego gracza (systemy domowe wyeliminowanych graczy się liczą); musisz
  mieć ściśle więcej niż każdy z 2 sąsiadów (U4).
- **P22** Build Defenses / Construct Massive Cities: struktury poza WŁASNYM systemem domowym liczonego gracza,
  zarówno dla ciebie, jak i dla każdego sąsiada; Build Defenses: ściśle więcej niż każdy z 2 sąsiadów;
  Construct Massive Cities: ściśle więcej niż suma 2 sąsiadów z najniższymi wynikami (U4).
- **P23** Protect the Border / Improve Infrastructure: licz systemy inne niż twój system domowy z co najmniej
  1 twoją strukturą (system domowy innego gracza się liczy; jeden system liczy się raz; Floating Factory się
  liczy - U5).
- **P24** Nowe sekretne cele - Produce en Masse: połączone PRODUCTION twoich jednostek w jednym systemie, który
  nie jest systemem domowym żadnego gracza (PRODUCTION planety z Aerie Hololattice nie jest jednostką i się nie
  liczy); Destroy Heretical Works: purge 2 fragmenty i wyczerpaj 1 gotową planetę, którą kontrolujesz, z cechą
  pasującą do typu jednego z purgowanych fragmentów, fragment Unknown pasuje do dowolnej cechy, nie zdobywasz
  reliktu (oficjalne `/1`); Form a Spy Network: odrzuć 5 kart akcji w fazie statusu i miej 1+ statków w systemie
  przylegającym do Mecatol Rex albo do systemu domowego innego gracza.
- **Raise a Fleet (decyzja użytkownika 2026-12-16):** w PAX 1.1 obowiązuje dosłowny odczyt tekstu beta 0.1 -
  wszystkie trzy systemy tylko nie mogą być własnym systemem domowym gracza punktującego; statki w systemie
  domowym innego gracza się liczą. Oficjalny Raise a Fleet bez zmian.

### Poza zakresem PAX 1.1

- Agendy i relikty Black Spectrum (zostają wyłączone z PAX, jak wcześniej).
- Discordant Stars (4 technologie i 4 jednostki BSP dotyczą tylko tych frakcji).
- 4 monumenty BSP.
- Political Secret Black Spectrum (w PAX wygrywa wersja Absol, rozdz. 8).
- Special Session (D6).

Teksty Beta 0.1 mogą się jeszcze zmienić: autor nazywa Intimidate Council 3 i Lead from the Front 5 „a test”
(sprawdzenie balansu).
