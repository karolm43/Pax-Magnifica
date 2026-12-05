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
| Cele publiczne (27) i sekretne (18) | Black Spectrum | 45 |
| Technologie, w tym 11 ulepszeń jednostek | Black Spectrum | 46 |
| Mechy | Black Spectrum | 8 |
| Liderzy | Black Spectrum | 22 |
| Przełomy | Black Spectrum | 3 |
| Notki, w tym 10 osobnych Alliance | Black Spectrum | 25 |
| Karty akcji | Black Spectrum | 9 (12 kart w talii) |
| Eksploracja | Black Spectrum | 3 (8 kart w talii) |
| Plot (Firmament / Obsidian) | Black Spectrum | 5 |
| Agendy | Absol | 57 (60 kart w talii) |
| [[pax-karty#Political Secret\|Political Secret]] | Absol | 1 |
| Relikty | Mieszane | według rozdziału 3 |
| **Razem** | | **224 + relikty** |

**Poza zakresem:** agendy Black Spectrum, technologie i mechy Absol, Discordant Stars (4 technologie i 4 jednostki BSP dotyczą tylko tych frakcji), 4 monumenty BSP.

### To głównie podmiany istniejących kart
Z 224 pozycji **217 podmienia kartę oficjalną**. Bez oficjalnego odpowiednika o tej samej nazwie jest 7 agend Absol:
[[pax-karty#Affimation of Divine Right|Affirmation of Divine Right]], [[pax-karty#Discretionary Spending|Discretionary Spending]], [[pax-karty#Emergency Session (x4)|Emergency Session]], [[pax-karty#Hyperlane Development Program|Hyperlane Development Program]],
[[pax-karty#Pax Magnifica, Bellum Gloriosum|Pax Magnifica Bellum Gloriosum]], [[pax-karty#Preservation of Historical Sites|Preservation of Historical Sites]], [[pax-karty#Term Limits|Term Limits]]. Nowe są też 4 dodatkowe relikty Absol.

| Skala zmiany względem karty oficjalnej | Black Spectrum | Absol (agendy + [[pax-karty#Political Secret\|Political Secret]]) |
|---|---|---|
| Tylko liczby | 12 | 0 |
| Tekst oficjalny prawie cały zostaje, dochodzi warunek lub efekt | 60 | 14 |
| Część tekstu zmieniona | 49 | 28 |
| Tekst w większości nowy | 45 | 9 |
| Bez oficjalnego odpowiednika | 0 | 7 |

Podział powstał z automatycznego porównania tekstów, więc jest przybliżony. Mała zmiana tekstu może nadal wymagać nowej mechaniki.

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
| D9  | **Nazwa i wersja**                                               | „PAX 1.0”. Późniejsze zmiany idą do PAX 1.1 albo 2.0, żeby stare zapisy działały                                                                                                                   | PAX 1.0          |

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

- **Publiczne, I stopień:** [[pax-karty#Amass Wealth|Amass Wealth]] · [[pax-karty#Develop Weaponry|Develop Weaponry]] · [[pax-karty#Diversify Research|Diversify Research]] · [[pax-karty#Engineer a Marvel|Engineer a Marvel]] · [[pax-karty#Erect a Monument|Erect a Monument]] · [[pax-karty#Expand Borders|Expand Borders]] · [[pax-karty#Explore Deep Space|Explore Deep Space]] · [[pax-karty#Intimidate Council|Intimidate Council]] · [[pax-karty#Lead from the Front|Lead from the Front]] · [[pax-karty#Make History|Make History]] · [[pax-karty#Negotiate Trade Routes|Negotiate Trade Routes]] · [[pax-karty#Populate the Outer Rim|Populate the Outer Rim]] · [[pax-karty#Raise a Fleet|Raise a Fleet]] · [[pax-karty#Sway the Council|Sway the Council]]
- **Publiczne, II stopień:** [[pax-karty#Become a Legend|Become a Legend]] · [[pax-karty#Centralize Galactic Trade|Centralize Galactic Trade]] · [[pax-karty#Command an Armada|Command an Armada]] · [[pax-karty#Control the Borderlands|Control the Borderlands]] · [[pax-karty#Found a Golden Age|Found a Golden Age]] · [[pax-karty#Galvanize the People|Galvanize the People]] · [[pax-karty#Hold Vast Reserves|Hold Vast Reserves]] · [[pax-karty#Manipulate Galactic Law|Manipulate Galactic Law]] · [[pax-karty#Master the Sciences|Master the Sciences]] · [[pax-karty#Patrol Vast Territories|Patrol Vast Territories]] · [[pax-karty#Reclaim Ancient Monuments|Reclaim Ancient Monuments]] · [[pax-karty#Revolutionize Warfare|Revolutionize Warfare]] · [[pax-karty#Subdue the Galaxy|Subdue the Galaxy]]
- **Sekretne:** [[pax-karty#Adapt New Strategies|Adapt New Strategies]] · [[pax-karty#Become the Gatekeeper|Become the Gatekeeper]] · [[pax-karty#Brave the Void|Brave the Void]] · [[pax-karty#Demonstrate Your Power|Demonstrate Your Power]] · [[pax-karty#Dictate Policy|Dictate Policy]] · [[pax-karty#Establish Hegemony|Establish Hegemony]] · [[pax-karty#Foster Cohesion|Foster Cohesion]] · [[pax-karty#Fuel the War Machine|Fuel the War Machine]] · [[pax-karty#Gather a Mighty Fleet|Gather a Mighty Fleet]] · [[pax-karty#Hoard Raw Materials|Hoard Raw Materials]] · [[pax-karty#Learn the Secrets of the Cosmos|Learn the Secrets of the Cosmos]] · [[pax-karty#Master the Laws of Physics|Master the Laws of Physics]] · [[pax-karty#Mechanize The Military|Mechanize The Military]] · [[pax-karty#Seize an Icon|Seize an Icon]] · [[pax-karty#Spark a Rebellion|Spark a Rebellion]] · [[pax-karty#Strengthen Bonds|Strengthen Bonds]] · [[pax-karty#Threaten Enemies|Threaten Enemies]] · [[pax-karty#Unveil Flagship|Unveil Flagship]]

**[[pax-karty#5. Technologie Black Spectrum|5. Technologie Black Spectrum]]**

- **Ogólne:** [[pax-karty#Antimass Deflectors|Antimass Deflectors]] · [[pax-karty#Assault Cannon|Assault Cannon]] · [[pax-karty#Dacxive Animators|Dacxive Animators]] · [[pax-karty#Duranium Armor|Duranium Armor]] · [[pax-karty#Fleet Logistics|Fleet Logistics]] · [[pax-karty#Graviton Laser System|Graviton Laser System]] · [[pax-karty#Gravity Drive|Gravity Drive]] · [[pax-karty#Hyper Metabolism|Hyper Metabolism]] · [[pax-karty#Infantry II|Infantry II]] · [[pax-karty#Integrated Economy|Integrated Economy]] · [[pax-karty#Magen Defense Grid|Magen Defense Grid]] · [[pax-karty#Neural Motivator|Neural Motivator]] · [[pax-karty#Plasma Scoring|Plasma Scoring]] · [[pax-karty#Predictive Intelligence|Predictive Intelligence]] · [[pax-karty#Psychoarchaeology|Psychoarchaeology]] · [[pax-karty#Sarween Tools|Sarween Tools]] · [[pax-karty#Scanlink Drone Network|Scanlink Drone Network]] · [[pax-karty#Self-Assembly Routines|Self-Assembly Routines]] · [[pax-karty#Sling Relay|Sling Relay]] · [[pax-karty#Space Dock II|Space Dock II]] · [[pax-karty#Transit Diodes|Transit Diodes]] · [[pax-karty#X-89 Bacterial Weapon|X-89 Bacterial Weapon]]
- **Frakcyjne:** [[pax-karty#Bioplasmosis (arborec)|Bioplasmosis (arborec)]] · [[pax-karty#Letani Warrior II (arborec)|Letani Warrior II (arborec)]] · [[pax-karty#Aerie Hololattice (argent)|Aerie Hololattice (argent)]] · [[pax-karty#4X41C "Helios" V2 (bastion)|4X41C "Helios" V2 (bastion)]] · [[pax-karty#Dimensional Tear II (cabal)|Dimensional Tear II (cabal)]] · [[pax-karty#Dimensional Splicer (ghost)|Dimensional Splicer (ghost)]] · [[pax-karty#Production Biomes (hacan)|Production Biomes (hacan)]] · [[pax-karty#E-Res Siphons (jolnar)|E-Res Siphons (jolnar)]] · [[pax-karty#Spatial Conduit Cylinders (jolnar)|Spatial Conduit Cylinders (jolnar)]] · [[pax-karty#Inheritance Systems (l1z1x)|Inheritance Systems (l1z1x)]] · [[pax-karty#Super Dreadnought II (l1z1x)|Super Dreadnought II (l1z1x)]] · [[pax-karty#L4 Disruptors (letnev)|L4 Disruptors (letnev)]] · [[pax-karty#Crimson Legionnaire II (mahact)|Crimson Legionnaire II (mahact)]] · [[pax-karty#Magmus Reactor (muaat)|Magmus Reactor (muaat)]] · [[pax-karty#Prototype War Sun II (muaat)|Prototype War Sun II (muaat)]] · [[pax-karty#Floating Factory II (saar)|Floating Factory II (saar)]] · [[pax-karty#Valkyrie Particle Weave (sardakk)|Valkyrie Particle Weave (sardakk)]] · [[pax-karty#Advanced Carrier II (sol)|Advanced Carrier II (sol)]] · [[pax-karty#Spec Ops II (sol)|Spec Ops II (sol)]] · [[pax-karty#Hegemonic Trade Policy (winnu)|Hegemonic Trade Policy (winnu)]] · [[pax-karty#Lazax Gate Folding (winnu)|Lazax Gate Folding (winnu)]] · [[pax-karty#Instinct Training (xxcha)|Instinct Training (xxcha)]] · [[pax-karty#Impulse Core (yin)|Impulse Core (yin)]] · [[pax-karty#Yin Spinner (yin)|Yin Spinner (yin)]]

**[[pax-karty#6. Liderzy, mechy, przełomy i karty Plot (Black Spectrum)|6. Liderzy, mechy, przełomy i karty Plot (Black Spectrum)]]**

- **Liderzy:** [[pax-karty#Dirzuga Rophal (arborec commander)|Dirzuga Rophal (arborec commander)]] · [[pax-karty#Trrakan Aun Zulok (argent commander)|Trrakan Aun Zulok (argent commander)]] · [[pax-karty#Emissary Taivra (ghost agent)|Emissary Taivra (ghost agent)]] · [[pax-karty#Sai Seravus (ghost commander)|Sai Seravus (ghost commander)]] · [[pax-karty#I48S (l1z1x agent)|I48S (l1z1x agent)]] · [[pax-karty#2RAM (l1z1x commander)|2RAM (l1z1x commander)]] · [[pax-karty#Viscount Unlenn (letnev agent)|Viscount Unlenn (letnev agent)]] · [[pax-karty#Rear Admiral Farran (letnev commander)|Rear Admiral Farran (letnev commander)]] · [[pax-karty#Darktalon Treilla (letnev hero)|Darktalon Treilla (letnev hero)]] · [[pax-karty#Suffi An (mentak agent)|Suffi An (mentak agent)]] · [[pax-karty#S'ula Mentarion (mentak commander)|S'ula Mentarion (mentak commander)]] · [[pax-karty#Ipswitch, Loose Cannon (mentak hero)|Ipswitch, Loose Cannon (mentak hero)]] · [[pax-karty#Magmus (muaat commander)|Magmus (muaat commander)]] · [[pax-karty#T'ro (sardakk agent)|T'ro (sardakk agent)]] · [[pax-karty#Sh'val, Harbinger (sardakk hero)|Sh'val, Harbinger (sardakk hero)]] · [[pax-karty#Evelyn DeLouis (sol agent)|Evelyn DeLouis (sol agent)]] · [[pax-karty#Claire Gibson (sol commander)|Claire Gibson (sol commander)]] · [[pax-karty#Rickar Rickani (winnu commander)|Rickar Rickani (winnu commander)]] · [[pax-karty#Mathis Mathinus (winnu hero)|Mathis Mathinus (winnu hero)]] · [[pax-karty#Ggrocuto Rinn (xxcha agent)|Ggrocuto Rinn (xxcha agent)]] · [[pax-karty#Elder Qanoj (xxcha commander)|Elder Qanoj (xxcha commander)]] · [[pax-karty#Dannel of the Tenth (yin hero)|Dannel of the Tenth (yin hero)]]
- **Mechy:** [[pax-karty#Letani Behemoth (arborec)|Letani Behemoth (arborec)]] · [[pax-karty#Viper EX-23 (firmament)|Viper EX-23 (firmament)]] · [[pax-karty#Moll Terminus (mentak)|Moll Terminus (mentak)]] · [[pax-karty#Ember Colossus (muaat)|Ember Colossus (muaat)]] · [[pax-karty#Viper Hollow (obsidian)|Viper Hollow (obsidian)]] · [[pax-karty#Valkyrie Exoskeleton (sardakk)|Valkyrie Exoskeleton (sardakk)]] · [[pax-karty#Reclaimer (winnu)|Reclaimer (winnu)]] · [[pax-karty#Moyin's Ashes (yin)|Moyin's Ashes (yin)]]
- **Przełomy:** [[pax-karty#The Sowing (firmament)|The Sowing (firmament)]] · [[pax-karty#The Reaping (obsidian)|The Reaping (obsidian)]] · [[pax-karty#Archon's Gift (xxcha)|Archon's Gift (xxcha)]]
- **Plot (Firmament / Obsidian):** [[pax-karty#Seethe|Seethe]] · [[pax-karty#Assail|Assail]] · [[pax-karty#Enervate|Enervate]] · [[pax-karty#Siphon|Siphon]] · [[pax-karty#Extract|Extract]]

**[[pax-karty#7. Notki, karty akcji i eksploracja|7. Notki, karty akcji i eksploracja]]**

- **Notki Black Spectrum:** [[pax-karty#Antivirus (nekro)|Antivirus (nekro)]] · [[pax-karty#Creuss Iff (ghost)|Creuss Iff (ghost)]] · [[pax-karty#Fires of the Gashlai (muaat)|Fires of the Gashlai (muaat)]] · [[pax-karty#Gift of Prescience (naalu)|Gift of Prescience (naalu)]] · [[pax-karty#Malevolency (obsidian)|Malevolency (obsidian)]] · [[pax-karty#Military Support (sol)|Military Support (sol)]] · [[pax-karty#Political Favor (xxcha)|Political Favor (xxcha)]] · [[pax-karty#Promise of Protection (mentak)|Promise of Protection (mentak)]] · [[pax-karty#Ragh's Call (saar)|Ragh's Call (saar)]] · [[pax-karty#Spy Net (yssaril)|Spy Net (yssaril)]] · [[pax-karty#Strike Wing Ambuscade (argent)|Strike Wing Ambuscade (argent)]] · [[pax-karty#Support for the Throne|Support for the Throne]] · [[pax-karty#Tekklar Legion (sardakk)|Tekklar Legion (sardakk)]] · [[pax-karty#Trade Convoys (hacan)|Trade Convoys (hacan)]] · [[pax-karty#War Funding (letnev)|War Funding (letnev)]]
- **Alliance: osobna wersja dla 10 frakcji:** [[pax-karty#Arborec Alliance|Arborec Alliance]] · [[pax-karty#Argent Alliance|Argent Alliance]] · [[pax-karty#Creuss Alliance|Creuss Alliance]] · [[pax-karty#L1Z1X Alliance|L1Z1X Alliance]] · [[pax-karty#Letnev Alliance|Letnev Alliance]] · [[pax-karty#Mentak Alliance|Mentak Alliance]] · [[pax-karty#Muaat Alliance|Muaat Alliance]] · [[pax-karty#Sol Alliance|Sol Alliance]] · [[pax-karty#Winnu Alliance|Winnu Alliance]] · [[pax-karty#Xxcha Alliance|Xxcha Alliance]]
- **Karty akcji Black Spectrum:** [[pax-karty#Bribery|Bribery]] · [[pax-karty#Confusing Legal Text|Confusing Legal Text]] · [[pax-karty#Construction Rider|Construction Rider]] · [[pax-karty#Direct Hit (x4)|Direct Hit (x4)]] · [[pax-karty#Ghost Squad|Ghost Squad]] · [[pax-karty#Hack Election|Hack Election]] · [[pax-karty#Overrule|Overrule]] · [[pax-karty#Salvage|Salvage]] · [[pax-karty#Tactical Bombardment|Tactical Bombardment]]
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

### P3. Cele (45)
- Nowe progi, warunki i płatności, podgląd postępu celu.
- **Warunek:** każdy cel ma test „spełniony”, „prawie spełniony” i „niespełniony”.

### P4. Technologie (46) i mechy (8)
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

**Rozmiar prac:** nie podaję liczby dni, bo trzeba najpierw zamknąć P0 i potwierdzić podział na karty proste i nowe mechaniki. To nadal duży projekt, ale 86 z 224 pozycji to same liczby albo dodatek do prawie niezmienionego tekstu oficjalnego, więc wykorzystamy dużo istniejącego kodu.

---

## 13. Co zrobić teraz

1. Przejrzyj rozdział 2 (decyzje D1-D9).
2. W pliku [[pax-karty]] wybierz relikty (rozdział 3).
3. W pozostałych rozdziałach tego pliku zmień tylko wyjątki.
4. Przy okazji rozmowy z autorami Black Spectrum zapytaj o pytania z rozdziału 4 planu [[pax-balans-plan]].
5. Przełącz agenta na `orchestrator` i wskaż ten plik.
