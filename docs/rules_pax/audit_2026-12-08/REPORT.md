# PAX rulings: pytania do decyzji (audyt 2026-12-08)

Ten plik zbiera punkty PAX, w których nasz korpus rozstrzyga więcej, niż mówi tekst karty, albo inaczej niż mówi jego własne źródło. Odpowiadaj numerem i literą, np. `H3 b` albo `K2 a`; własne słowa też są w porządku. Pozycja bez odpowiedzi zostaje przy obecnym zachowaniu (a). Każda pozycja pochodzi z dwóch plików `raw_*` w tym folderze, bez dopisywania reguł.

## Już zdecydowane 2026-12-08 (nie odpowiadaj)

- Research Grant Reallocation może użyć Inheritance Systems (`research-grant-reallocation/2`).
- Confusing Legal Text dostaje nowy tekst: "treated as the player who cast the most votes" (`confusing-legal-text/*`).
- Wormhole Reconstruction z Enforced Travel Ban: zamiana nic nie robi (`wormhole-reconstruction/2`).
- Seethe idzie za oficjalną zasadą struktury i kontroli.
- Lądowanie Claire Gibson to oferta po ruchu, na planetach na trasie.
- Integrated Economy liczy dok traktowany jak domowy (Space Dock II itd.), i do stawiania w sąsiednim systemie, i do tokenu.
- X-89 klauzula 2 działa przy każdym zniszczeniu (`x-89-bacterial-weapon/3`).

## Sprzeczności

Miejsce, gdzie korpus mówi coś innego niż źródło, na które sam się powołuje. a) to stan obecny, b) to druga strona. Numery K nie pokrywają się z numeracją w plikach raw.

**K1. Ixthian Artifact, wynik 0 na kości.**
Korpus: `docs/rules_pax/C_agendas.md:316` mówi, że 0 niszczy jednostki.
Karta: 7-10 daje badania, 1-6 daje zniszczenie (`assets/data/agendas/absol.json`, `absol_artifact` text1), a `docs/rules_tirules/C_relics.md:47` mówi "The '0' side of the d10 represents a result of 10".
a) 0 niszczy. b) 0 czyta się jako 10, więc badania.


**Decyzja:** B

**K2. Colonial Redistribution, podział usuniętych jednostek.**
Korpus: `docs/rules_pax/C_agendas.md:145` stawia wszystkie usunięte jednostki na jednej planecie.
Karta: "places the removed units on **1 or more planets** they control in their home system" (`absol_redistribution` text1).
a) jedna planeta. b) podział na kilka planet, jak mówi karta.

**Decyzja:** B

**K3. Tokeny kontroli, zapas czy brak limitu.**
Korpus: `docs/rules_pax/C_agendas.md:40` bierze tokeny z rezerw, więc zapas może się skończyć.
Źródło: `docs/rules_tirules/R_control.md:26` mówi "Control tokens are not component limited".
a) zapas z rezerw może się skończyć. b) tokeny bez limitu, brak puli. To samo pytanie co L1.

**Decyzja:** B

**K4. Remisy rozstrzygane kolejnością od speakera.**
Korpus: `docs/rules_pax/C_agendas.md:188` i `:519` każą rozstrzygać remis w kolejności od speakera.
FAQ: `docs/rules_pax/SOURCE_absol_faq.md:59-60` mówi, że speaker wybiera jednego z remisujących, i tak samo stoi w tym samym pliku w `C_agendas.md:30`.
a) kolejność od speakera. b) speaker wybiera. Także H7 i H19.

**Decyzja:** B

**K5. Zakres zakazu Ceasefire.**
Korpus: `docs/rules_pax/C_agendas.md:687` rozciąga zakaz na każde przekazanie.
Karta: "Players may not receive Ceasefire promissory notes matching their color **as part of transactions**" (`absol_pax` text1).
a) każde przekazanie. b) tylko transakcje. Także H22.

**Decyzja:** B

**K6. Cele "outside of your home system".**
Korpus: `docs/rules_pax/C_objectives.md:24, 161, 166, 217, 356` (plus `:208`, `:284`, `:331`) wyklucza tylko dom zdobywającego.
Tirules: `docs/rules_tirules/C_objectives.md:159` i `:369` przy tym samym brzmieniu mówią, że planeta nie może leżeć w domu żadnego gracza.
a) tylko dom zdobywającego. b) dom każdego gracza. Korpus powołuje decyzję użytkownika z 2026-12-05 (`C_objectives.md:167, 357`), więc pytanie brzmi, czy nadpisujemy tirules dla wszystkich takich kart, nie tylko dla Expand Borders. Także H29.

**Decyzja:** A

**K7. Construction Rider, warunek produkcji.**
Korpus: `docs/rules_pax/C_action_cards.md:62` podaje klauzulę Production bezwarunkowo.
Tirules: `docs/rules_tirules/C_action_cards.md:65` wiąże ją z "while they own the *Minister of Industry* law".
a) bezwarunkowo. b) tylko przy prawie Minister of Industry.

**Decyzja:** b

**K8. Bribery, głos przed zagraniem noty.**
Korpus: `docs/rules_pax/C_action_cards.md:32` trzyma oficjalne "must have cast at least 1 vote" (`docs/rules_tirules/C_action_cards.md:28`).
Karta: PAX (`bsp_bribery`) mówi tylko "add 2 additional votes to your total", a okno to "After the votes cast on an agenda are tallied"; intro pliku (`C_action_cards.md:27-28`) mówi, że oficjalne rulingi o głosowaniu speakera już nie obowiązują.
a) warunek zostaje. b) warunek znika, notę można zagrać bez wcześniejszego głosu.

**Decyzja:** A

**K9. Intro pliku agend kontra dane.**
Korpus: `docs/rules_pax/C_agendas.md:18-19` twierdzi, że żadna agenda PAX nie powtarza oficjalnego tekstu.
Dane: `absol_covert` w `assets/data/agendas/absol.json` to oficjalny tekst *Covert Legislation* z `pok.json` (`covert`) dosłownie, rozdzielony na `target` i `text1`, z jednym dodanym zdaniem o Emergency Session i bez "Instead,". Dlatego pięć oficjalnych rulingów Covert pasuje bez zmian.
a) zdanie w intro jest błędne, rulingi zostają. b) kopia jest wariantem, intro zostaje, a rulingi Covert wymagają przeglądu.

**Decyzja:** a

**K10. Magen Defense Grid, kto rozdaje trafienie.**
Korpus: `docs/rules_pax/C_technology.md:84` każe rozdawać trafienie właścicielowi trafienia.
To samo: `:88` (za `C_technology.md#Magen Defense Grid ΩΩ`) każe wybierać właścicielowi Magen, i tak mówi karta "produce 1 hit and assign it to 1 of your opponent's ground forces" (`assets/data/technologies/black_spectrum.json:166`).
a) rozdaje właściciel trafienia. b) wybiera właściciel Magen. Także H36.

**Decyzja:**  B

**K11. Prototype War Sun II, czas działania.**
Korpus: `docs/rules_pax/C_technology.md:359` mówi "A component action lasts to the end of the turn".
Korpus: `docs/rules_pax/C_units.md:112` mówi, że efekt kończy się z walką, którą zaczęła akcja komponentu.
a) do końca tury. b) do końca walki. Także L91 i H42.

**Decyzja:** tutaj o action to chodzi o dowolną action jak karta strategi akcji albo aktywacja nie tylko walka i to całą taka akcja czyli do końa tury tak naprawdę

**K12. Ragh's Call, moment czytania kontroli.**
Korpus: `docs/rules/R67.md:559` czyta "that **was** not controlled by the Saar player".
Karta: "that **is** not controlled" (`assets/data/promissory_notes/black_spectrum.json:85`). R67 to nasze streszczenie, więc źródłem jest karta.
a) brzmienie z R67 (was). b) brzmienie karty (is). Także H33.

**Decyzja:** A

**K13. Darktalon Treilla, moment purge.**
Karta: "At the end of that game round, gain 2 command tokens and purge this card" (`assets/data/leaders/black_spectrum.json:76`).
Korpus: `docs/rules_pax/C_leaders.md:161` czyści kartę po rozstrzygnięciu akcji, a `R_leaders.md` ("A hero is purged after its abilities are resolved") jest ogólne; PAX stawia tekst karty pierwszy (`docs/rules_pax/C_leaders.md:4-5`).
a) purge po rozstrzygnięciu. b) purge na koniec rundy, jak mówi karta. Także L42.

**Decyzja:** b

**K14. Marionettes kontra The Reaping.**
Korpus: `docs/rules_pax/F_firmament.md:121` mówi, że zakryta karta nie ma pionkowanych graczy.
Korpus: `docs/rules_pax/F_firmament.md:259` liczy tokeny na zakrytych kartach.
a) tokeny na zakrytych kartach liczą się do The Reaping. b) nie liczą się, zgodnie z `:121`. Także H46 i L118.

**Decyzja:** a

**K15. Noty bez legalnego celu.**
Korpus: `military-support/5` i `promise-of-protection/6` odmawiają zagrania noty bez celu.
Korpus: `political-favor/6` i `trade-convoys/6` pozwalają zagrać notę, która nic nie robi.
a) zostaje obecny podział na karty. b) jedna doktryna dla wszystkich not. Także L62, L64, L66, L72.

**Decyzja:** b

**K16. Valkyrie Particle Weave, tekst z innej karty.**
Korpus: `docs/rules_pax/C_technology.md:477` wspomina "the rift roll".
Karta: `assets/data/technologies/black_spectrum.json:367` nie ma tego zwrotu, należy on do G'hom Sek'kus.
a) zwrot zostaje w rulingu. b) zwrot znika, zostaje sam warunek miejsca. Także H40.

**Decyzja:** NIE ROZUMIEM

## Częste w grze (H)

Punkt, który w grze wychodzi często. `Teraz` to obecne zachowanie, `b)` to druga możliwość.

### Agendy

**H1. Anti-Intellectual Revolution** (`A/anti-intellectual-revolution/2`, linia 49)
Teraz: gracz sam wybiera, którą technologię oddać przy remisie liczby prerekwizytów.
Karta: "returns 1 technology they own with the most prerequisites to their technology decks"
a) zostaje jak jest. b) wybiera speaker, bo to on rozstrzyga wynik.

**Decyzja:** 

**H2. Arms Reduction** (`A/arms-reduction/2`, linia 74)
Teraz: każdy gracz sam wybiera, które z jego krążowników giną.
Karta: "destroys all of their dreadnoughts and half of their cruisers (rounding up)"
a) zostaje jak jest. b) rozstrzygający wybiera krążowniki i systemy, ustalona jest tylko liczba.

**Decyzja:** 

**H3. Articles of War** (`A/articles-of-war/2`, linia 89)
Teraz: odrzucenie 1 tokenu zawiesza prawo dla wszystkich w tej akcji taktycznej.
Karta: "may discard 1 control token to ignore the effects of this law during that tactical action"
a) zostaje jak jest. b) tylko odrzucający ignoruje prawo.

**Decyzja:** 

**H4. Checks and Balances** (`A/checks-and-balances/4`, linia 104)
Teraz: odłożona zdobyta karta celu może zostać zdobyta drugi raz.
Karta: "shuffle all scored secret objectives back into the deck. Players do not gain or lose victory points as a result of this"
a) zostaje jak jest. b) karta zachowuje znacznik zdobycia, więc można ją dobrać, ale nie zdobyć ponownie.

**Decyzja:** 

**H5. Classified Document Leak** (`A/classified-document-leaks/7`, linia 134)
Teraz: główny głosujący zawsze bierze 2 karty akcji, gdy jest właścicielem celu.
Karta: "may immediately score it, if they meet the requirements, or draw 2 action cards if they do not"
a) zostaje jak jest. b) "or" to wybór: można dobrać karty nawet wtedy, gdy da się zdobyć cel.

**Decyzja:** 

**H6. Colonial Redistribution** (`A/colonial-redistribution/3`, linia 145)
Teraz: wszystkie usunięte jednostki lądują na jednej planecie.
Karta: "places the removed units on **1 or more planets** they control in their home system"
a) zostaje jak jest. b) kontroler rozdziela jednostki na kilka planet. Także K2.

**Decyzja:** B

**H7. Conventions of War** (`A/conventions-of-war/2`, linia 188)
Teraz: remis o "most cultural planets" rozstrzyga kolejność od speakera.
Karta: "must give 1 promissory note to the other player with the most cultural planets"
a) zostaje jak jest. b) speaker wybiera jednego z remisujących (`SOURCE_absol_faq.md:59-60`). Także K4.

**Decyzja:** 

**H8. Economic Equality** (`A/economic-equality/2`, linia 218)
Teraz: wartość 3 jest sztywna, modyfikatory jej nie ruszają, a gracz powyżej 3 oddaje nadwyżkę.
Karta: "All players have a commodity value of 3"
a) zostaje jak jest. b) modyfikatory dokładają się do 3, a ograniczane są tylko przyszłe zyski.

**Decyzja:** 

**H9. Galactic Crisis Pact** (`A/galactic-crisis-pact/7`, linia 270)
Teraz: kto wziął darmowe secondary, nie może już zapłacić za primary.
Karta: "may choose to spend a token from their strategy pool in order to resolve the primary ability, instead"
a) zostaje jak jest. b) "instead" zastępuje tylko darmowe secondary w tym wyborze, więc obie opcje są możliwe.

**Decyzja:**  

**H10. Imperial Arbiter** (`A/imperial-arbiter/3`, linia 288)
Teraz: planeta płaci w całości, a limit inicjatywy bierze się z zadeklarowanej influencji.
Karta: "may spend ... up to 8 influence to swap 1 of their strategy cards with a strategy card that has an initiative value equal to or less than the influence spent"
a) zostaje jak jest. b) planeta może płacić częściowo, a limit idzie za influencją wyczerpanych planet.

**Decyzja:** 

**H11. Incentive Program** (`A/incentive-program/2`, linia 297)
Teraz: cel jest zdobywany w fazie agend, z zapłatą wliczoną.
Karta: "may immediately score that objective, if they meet the requirements"
a) zostaje jak jest. b) "requirements" obejmuje timing fazy statusu dla celów ze spend, więc teraz nie da się zdobyć.

**Decyzja:** 

**H12. Ixthian Artifact** (`A/ixthian-artifact/8`, linia 316)
Teraz: wynik 0 niszczy jednostki.
Karta: "If the result is 7-10, each player may research 2 technologies. If the result is 1-6, destroy all units ..."
a) zostaje jak jest. b) 0 to 10 (`C_relics.md:47`), więc badania. Także K1.

**Decyzja:** 

**H13. Ixthian Artifact** (`A/ixthian-artifact/9`, linia 318)
Teraz: późniejszy kontroler Mecatol Rex dostaje punkt przypisany do karty.
Karta: "The player who controls Mecatol Rex gains 1 victory point, and loses 1 victory point if they lose control of Mecatol Rex"
a) zostaje jak jest. b) punkt dostaje tylko kontroler w chwili rozstrzygnięcia.

**Decyzja:** 1 vp dla tego co teraz kontroluje i jak ktoś zdobędzie to też 1 vp start traci

**H14. Judicial Abolishment** (`A/judicial-abolishment/3`, linia 329)
Teraz: ujawnione po drodze nie-prawa idą na spód potasowane, a pusta talia kończy szukanie notką.
Karta: "Reveal cards from the bottom of the agenda deck until a law is revealed. Put that law into play."
a) zostaje jak jest. b) ujawnione karty są odrzucane (albo wracają w kolejności), a wyczerpana talia jest tasowana i szukanie leci dalej.

**Decyzja:** 

**H15. Minister of Sciences** (`A/minister-of-sciences/2`, linia 394)
Teraz: klauzula bez zasobów obejmuje też primary.
Karta: "does not need to spend resources to research technology as part of the Technology strategy card"
a) zostaje jak jest. b) "as part of the Technology strategy card" to secondary, czyli umiejętność nazwana tuż obok.

**Decyzja:** 

**H16. Mutiny** (`A/mutiny/3`, linia 431)
Teraz: "the speaker" to ten, kto właśnie wziął token.
Karta: "The player who cast the most votes 'For' takes the speaker token. ... If all players voted 'For', the speaker gains 1 additional victory point"
a) zostaje jak jest. b) "the speaker" to gracz, który trzymał token w chwili głosowania.

**Decyzja:** 

**H17. New Constitution** (`A/new-constitution/3`, linia 444)
Teraz: każdy dający sam wybiera odbiorcę noty.
Karta: "must give a player who voted 'For' a promissory note from their hand, if possible"
a) zostaje jak jest. b) odbiorców wybiera speaker albo głosujący "For".

**Decyzja:** 

**H18. Prophecy of Ixth** (`A/prophecy-of-ixth/2`, linia 475)
Teraz: prawo działa też bez właściciela, a producent 4 myśliwców bierze kartę nawet wbrew woli.
Karta: "If this card is in the common play area, a player **may** take it if they produce 4 or more fighters"
a) zostaje jak jest. b) bez właściciela klauzule o właścicielu nie działają, a "may take it" zostawia wzięcie dobrowolnym.

**Decyzja:** 

**H19. Regulated Conscription** (`A/regulated-conscription/1`, linia 519)
Teraz: remis o "most industrial planets" rozstrzyga kolejność od speakera.
Karta: "must give 1 promissory note to the other player with the most Industrial planets"
a) zostaje jak jest. b) speaker wybiera jednego z remisujących. Także K4.

**Decyzja:** 

**H20. Research Grant Allocation** (`A/research-grant-reallocation/3`, linia 541, bez źródła)
Teraz: wybrany gracz może nie badać niczego.
Karta: "The elected player researches any 1 non-faction technology" (bez "may")
a) zostaje jak jest. b) badanie jest obowiązkowe.

**Decyzja:** 

**H21. Hyperlane Development Program** (`A/hyperlane-development-program/3`, linia 674)
Teraz: przejście otwiera się dopiero, gdy zgodzą się wszyscy gracze z okrętami w systemie.
Karta: "Players may allow other players' ships to move through their ships in those systems"
a) zostaje jak jest. b) każde pozwolenie dotyczy tylko okrętów tego gracza, więc okręt mija zgadzających się i staje przy odmawiającym.

**Decyzja:** 

**H22. Pax Magnifica, Bellum Gloriosum** (`A/pax-magnifica-bellum-gloriosum/4`, linia 687)
Teraz: zakaz własnego koloru obejmuje każde przekazanie Ceasefire.
Karta: "Players may not receive Ceasefire promissory notes matching their color **as part of transactions**"
a) zostaje jak jest. b) zakaz dotyczy tylko transakcji, więc przy rozdawnictwie za "For" można dostać swój kolor. Także K5.

**Decyzja:** 

**H23. Pax Magnifica, Bellum Gloriosum** (`A/pax-magnifica-bellum-gloriosum/5`, linia 689)
Teraz: jedno okno produkcji, w jednym systemie, w kolejności głosowania.
Karta: "Players may use the PRODUCTION ability of any number of their units"
a) zostaje jak jest. b) każdy produkuje w każdym systemie z jednostkami PRODUCTION, w dowolnej kolejności.

**Decyzja:** 

**H24. Preservation of Historical Sites** (`A/preservation-of-historical-sites/1`, linia 694)
Teraz: planeta legendarna z załącznikiem płaci raz.
Karta: "gains 2 trade goods for each legendary planet or planet with attachments that they control"
a) zostaje jak jest. b) planeta spełnia oba warunki i płaci 4.

**Decyzja:** 

**H25. Preservation of Historical Sites** (`A/preservation-of-historical-sites/2`, linia 696)
Teraz: influencję płaci się automatycznie, a planeta bez pokrycia jest pomijana.
Karta: "Players must spend 1 influence to explore industrial planets and 2 influence to explore cultural planets"
a) zostaje jak jest. b) gracz decyduje za każdym razem, czy eksplorować; prawo zakazuje eksploracji bez zapłaty, ale jej nie wymusza.

**Decyzja:** B

### Karty akcji

**H26. Overrule** (`C_action_cards/overrule/3`, linia 128)
Teraz: wykonanie primary nie otwiera okna secondary.
Karta: "perform the primary ability of any strategy card"
a) zostaje jak jest. b) secondary otwiera się dla wszystkich jak zwykle.

**Decyzja:** 

**H27. Tactical Bombardment** (`C_action_cards/tactical-bombardment/3`, linia 154)
Teraz: trafienia mogą wyczerpać tylko gotowe planety, a każdy właściciel wybiera swoje.
Karta: "For each hit, exhaust 1 planet controlled by another player in that system"
a) zostaje jak jest. b) każda kontrolowana planeta w systemie, także wyczerpana, a trafienia rozdziela gracz karty.

**Decyzja:** 

### Eksploracja

**H28. Freelancers** (`C_exploration_cards/freelancers/3`, linia 56)
Teraz: wyprodukowana jednostka może wyjść poza aktywny system.
Karta: "You may produce 1 unit **in this system** with its cost reduced by 1"
a) zostaje jak jest. b) produkcja wymaga aktywnego systemu, więc karta działa tylko w akcji taktycznej w tym systemie.

**Decyzja:** 

### Cele

**H29. Cele "outside of your home system"** (`C_objectives/objectives/2`, `C_objectives/establish-hegemony/3`, `C_objectives/expand-borders/1`, `C_objectives/gather-a-mighty-fleet/1`, `C_objectives/hoard-raw-materials/3`, `C_objectives/mechanize-the-military/1`, `C_objectives/seize-an-icon/1`, `C_objectives/subdue-the-galaxy/1`; linie 24, 161, 166, 208, 217, 284, 331, 356)
Teraz: "outside of your home system" wyklucza tylko dom zdobywającego.
Karta: "Control 7 planets outside of The Fracture and your home system" (`bsp_expand_borders`); pozostałe karty mówią to samo słowami "outside of your home system" albo "other than your home system".
a) zostaje jak jest. b) wykluczony jest dom każdego gracza (`C_objectives.md` tirules:159 i :369). To samo pytanie co K6.

**Decyzja:** 

**H30. Foster Cohesion** (`C_objectives/foster-cohesion/3`, linia 184)
Teraz: wyeliminowani gracze nie liczą się do "all other players".
Karta: "Be neighbors with all other players and have at least 2 neighbors that are not neighbors with each other"
a) zostaje jak jest. b) wyeliminowani wciąż są graczami, więc cel staje się nieosiągalny po pierwszej eliminacji.

**Decyzja:** 

### Przywódcy

**H31. Ipswitch, Loose Cannon** (`C_leaders/ipswitch-loose-cannon/6`, linia 308)
Teraz: odwrót nie jest umiejętnością poruszającą okręty.
Karta: "Your opponent cannot resolve abilities that would move ships during this combat."
a) zostaje jak jest. b) odwrót porusza okręty i jest umiejętnością, więc jest zakazany, a to główne użycie obronne bohatera.

**Decyzja:** 

**H32. Mathis Mathinus** (`C_leaders/mathis-mathinus/1`, linia 346)
Teraz: primary zagrane przez bohatera nie otwiera okna secondary.
Karta: "You may purge this card to perform the primary ability of that strategy card."
a) zostaje jak jest. b) secondary idzie za każdym primary (`R_strategic_action.md:8`), więc inni dostają swoje okno.

**Decyzja:** 

### Weksle

**H33. Ragh's Call** (`ragh-s-call/1`, linia 217)
Teraz: klauzula czyta kontrolę gracza Saar przed zyskiem.
Karta: "a planet other than Mecatol Rex that is not controlled by the Saar player"
a) zostaje jak jest. b) czas teraźniejszy: w chwili triggera planeta jest już twoja, więc pasuje zawsze, także planeta zabrana Saarowi. Także K12.

**Decyzja:** 

**H34. Ragh's Call** (`ragh-s-call/3`, linia 221)
Teraz: cel musi przejść sprawdzenia stawiania struktur (jeden dok, brak stacji i DMZ).
Karta: "Remove 1 of your space docks from the game board and place it on that planet."
a) zostaje jak jest. b) karta tylko stawia dok, a dodatkowe warunki blokują ruch, na który karta pozwala.

**Decyzja:** 

### Relikty

**H35. Tyrant's Lament** (`tyrant-s-lament/2`, linia 289)
Teraz: "nie podlega kartom akcji" obejmuje celowanie, trafienia z kart i kwalifikowalność z kart.
Karta: "This unit is not affected by action cards"
a) zostaje jak jest. b) blokowane są tylko efekty nakładane na jednostkę, więc karta zmieniająca kwalifikowalność (Waylay) nadal działa. Na tym czytaniu stoi cała reszta tej sekcji (linie 291-341).

**Decyzja:** 

### Technologie

**H36. Magen Defense Grid** (`magen-defense-grid/2`, linia 84)
Teraz: trafienia PLANETARY SHIELD rozdziela właściciel trafienia w zwykłym kroku Assign Hits.
Karta: "produce 1 hit and assign it to 1 of your opponent's ground forces"
a) zostaje jak jest. b) wybiera właściciel karty, co mówi ten sam plik dwie linie dalej (linia 88). Także K10.

**Decyzja:** 

**H37. Assault Cannon** (`assault-cannon/6`, linia 131)
Teraz: "roll twice" podwaja każdą kość, także dodatkowe.
Karta: "your units of that type roll twice"
a) zostaje jak jest. b) jednostka wykonuje dwa razy swój normalny rzut, a nie rzuca dwa razy więcej kości w jednym rzucie.

**Decyzja:** 

**H38. X-89 Bacterial Weapon** (`x-89-bacterial-weapon/2`, linia 253)
Teraz: planeta musi być w aktywnym systemie, a zniszczenie przez trzeciego gracza też się liczy.
Karta: "After you destroy 1 or more of another player's ground forces on a planet during a tactical action"
a) zostaje jak jest. b) karta nie wymienia systemu, więc liczy się zniszczenie gdziekolwiek w akcji, a zniszczenie przez trzeciego to nie "you destroy".

**Decyzja:** 

**H39. Impulse Core** (`impulse-core/4`, linia 403)
Teraz: piechota jest darmowa i ląduje na jednej kontrolowanej planecie.
Karta: "you may produce a number of infantry in your home system, up to the number of your ships destroyed"
a) zostaje jak jest. b) "produce" zwykle znaczy zapłać koszt (`R_production.md:8-20`), a "in your home system" może obejmować przestrzeń.

**Decyzja:** 

**H40. Valkyrie Particle Weave** (`valkyrie-particle-weave/2`, linia 477)
Teraz: cele to planety w aktywnym systemie, karta się nie wyczerpuje, a punkt wspomina "the rift roll".
Karta: "commit 1 ground force from each planet in the active system and each planet in adjacent systems"
a) zostaje jak jest. b) karta mówi, skąd siły pochodzą, a nie dokąd idą; "the rift roll" nie ma źródła w tej karcie (należy do G'hom Sek'kus). Także K16.

**Decyzja:** 

### Jednostki

**H41. Super Dreadnought II** (`super-dreadnought-ii/5`, linia 86)
Teraz: umiejętność działa raz na inwazję, nawet przy kilku Super Dreadnought II.
Karta: "you may spend 1 token from your strategy pool to ready 1 of your technologies"
a) zostaje jak jest. b) każda jednostka to osobny obiekt z umiejętnością (`R_abilities.md:67`), więc każda może zadziałać.

**Decyzja:** 

**H42. Prototype War Sun II** (`prototype-war-sun-ii/6`, linia 112)
Teraz: efekt kończy się z walką, którą rozpoczęła akcja komponentu (jawne założenie).
Karta: "for the duration of that action"
a) zostaje jak jest. b) akcja trwa do końca tury, jak mówi `C_technology.md:359`. Także K11.

**Decyzja:** 

**H43. Valkyrie Exoskeleton** (`valkyrie-exoskeleton/5`, linia 202)
Teraz: Valkyrie zniszczona poza rozdziałem trafień nie produkuje trafienia.
Karta: "After this unit uses SUSTAIN DAMAGE or is destroyed during Ground Combat, it produces 1 hit."
a) zostaje jak jest. b) każde zniszczenie w walce naziemnej produkuje trafienie, bo karta nie wymienia okna rozdziału.

**Decyzja:** 

### Firmament

**H44. Plot cards** (`plot-cards/5`, linia 23)
Teraz: każda klauzula ujawnienia rozstrzyga się raz dla każdego pionkowanego gracza.
Karta: "capture each unit on a non-home planet controlled by the puppeted player" i "The player or players whose control tokens are on each plot card are the puppeted players for that plot."
a) zostaje jak jest. b) klauzula rozstrzyga się raz, a Obsidian wybiera jednego pionkowanego gracza, bo karty mówią "the puppeted player" (liczba pojedyncza).

**Decyzja:** 

**H45. Enervate** (`enervate/4`, linia 45, punkt `[C?]`)
Teraz: akcje strategiczne kilku pionkowanych graczy idą po kolei w kolejności tokenów, następna po zamknięciu okna secondary.
Karta: "Then, each other player may resolve its secondary ability."
a) zostaje jak jest. b) wszystkie klauzule ujawnienia idą jedną partią albo kolejność wybiera Obsidian.

**Decyzja:** 

**H46. Marionettes** (`x-marionettes/2`, linia 121)
Teraz: pionkowanych graczy ma tylko ujawniona karta.
Karta: "The player or players whose control tokens are on each plot card are the puppeted players for that plot."
a) zostaje jak jest. b) efekt stały nie ma warunku ujawnienia, więc zakryta karta z tokenem też daje pionkowanego gracza, co zakłada `x-the-reaping/3`. Także K14.

**Decyzja:** 

**H47. Myru Vos** (`o-myru-vos/3`, linia 190)
Teraz: silnik chroni typ okrętu, a nie okręty, które się ruszyły.
Karta: "SPACE CANNON cannot be used against those ships."
a) zostaje jak jest. b) chronione są tylko pojedyncze okręty, które się ruszyły, a identyczne okręty tego samego typu da się ostrzelać.

**Decyzja:** 

## Rzadkie (L)

Kolumna `teraz` to obecne zachowanie, `alternatywa (b)` to druga możliwość. Wiersze z ⚠️ nie mają źródła poza samą kartą.

| nr | karta | teraz | alternatywa (b) | point id | decyzja |
|---|---|---|---|--- | --- |
| L1 | Articles of War, Term Limits, Enforced Travel Ban, Fleet Regulations | tokeny kontroli pochodzą z rezerw i tam wracają, więc zapas może się skończyć | tokeny bez limitu komponentów (`R_control.md:26`), więc brak puli i braków | `A/agendas/9` |  |
| L2 | Anti-Intellectual Revolution | gracz z jednostkami poniżej 6 zasobów niszczy wszystkie | 6 to minimum, które gracz musi móc spełnić, a kto nie może, jest nietknięty | `A/anti-intellectual-revolution/3` |  |
| L3 | Arms Reduction | system musi mieć okręt głosującego w przestrzeni, a głosujący musi mieć okręt w rezerwach | "their units" obejmuje też siły lądowe i struktury, a brak okrętu w rezerwach to problem produkcji, nie warunek postawienia | `A/arms-reduction/5` |  |
| L4 | Articles of War | "Against" dostaje mecha po mechu, każdego można odmówić osobno | jedna decyzja na całe stawianie | `A/articles-of-war/3` |  |
| L5 | Clandestine Operations | "to their left" to następne miejsce zgodnie z ruchem wskazówek zegara, a usuwający wybiera pulę ofiary | "left" idzie za kolejnością silnika, a pulę wybiera ofiara (FAQ mówi tylko "any pool or pools") | `A/clandestine-operations/2` |  |
| L6 | Compensated Disarmament | odbiorca noty jest ustalony przed usunięciem jednostek | klauzula noty rozstrzyga się po usunięciu, więc własność czyta się po nim | `A/compensated-disarmament/7` |  |
| L7 | Covert Legislation | karta dobrana po ukrytym Emergency Session też jest ukryta | zamiennik dobiera się jawnie, a ukrycie dotyczyło pierwszego doboru | `A/covert-legislation/6` |  |
| L8 | Covert Legislation | ukryte Emergency Session znalezione przez Executive Order jest odrzucane i dobierane od nowa | kopia zachowuje klauzulę dodatkowej agendy i rozstrzyga się w następnej fazie agend | `A/covert-legislation/8` |  |
| L9 | Covert Legislation | Veto na Covert Legislation zostawia zagrane Emergency Session w grze | Veto odrzuca Covert razem z ukrytą agendą (tirules `C_agendas.md`:91), więc to, co wytworzyła, też znika | `A/covert-legislation/9` |  |
| L10 | Covert Legislation | Covert wzięty z dołu ukrywa dolną kartę i każdy zamiennik | "next card" zawsze znaczy wierzch, niezależnie od tego, skąd przyszło Covert | `A/covert-legislation/10` |  |
| L11 | Economic Equality | zwrot towarów nie jest "spend" | zwrot liczy się jako wydawanie dla efektów patrzących na wydawanie | `A/economic-equality/3` |  |
| L12 | Minister of Industry | +4 działa też na reliktowy dok (Plenary Orbital) | reliktowa jednostka z własnymi statystykami to nie "their space dock" (`SOURCE_absol_faq.md:210-214`) | `A/minister-of-industry/1` |  |
| L13 | Minister of Peace | oferta istnieje tylko przy tokenie strategicznym i nocie do oddania | z pustą ręką można zakończyć turę za token, bo karta nie ma "if able" | `A/minister-of-peace/4` |  |
| L14 | Minister of Policy ⚠️ | za krótka talia wraca do zwykłego losowego doboru | właściciel rozdaje, co jest, a gracze na końcu kolejki nic nie dostają | `A/minister-of-policy/2` |  |
| L15 | Political Censure | przekazanie tokenu po prostu nie następuje | token idzie dalej albo efekt dający jest blokowany i dający zatrzymuje token | `A/political-censure/5` |  |
| L16 | Search Warrant ⚠️ | kilku posiadaczy tokenów pytanych jest w kolejności inicjatywy od speakera, najpierw zgoda, potem przekazanie | kolejność wg stawiania tokenów albo speaker wybiera posiadacza | `A/search-warrant/5` |  |
| L17 | Seed of an Empire | równe głosy zachowują kolejność głosowania | speaker ustala kolejność remisujących (ma znaczenie, gdy not brakuje) | `A/seed-of-an-empire/2` |  |
| L18 | Discretionary Spending | utrata towarów nie jest "spend" | utrata towarów liczy się jako wydawanie | `A/discretionary-spending/5` |  |
| L19 | Emergency Session | kopia dobrana przez Executive Order jest od razu odrzucana | kopia zachowuje klauzulę dodatkowej agendy na następną fazę agend | `A/emergency-session/5` |  |
| L20 | Hyperlane Development Program | przechodzenie przez puste systemy jest darmowe, a źródła i celu nie liczy się | pusty system kosztuje 1, gdy jest celem (karta mówi "move through") | `A/hyperlane-development-program/2` |  |
| L21 | Hyperlane Development Program | stawianie kończy się, gdy głosujący nie ma okrętów w rezerwach | karta nie ma limitu, a brak w rezerwach to zapas, nie warunek | `A/hyperlane-development-program/4` |  |
| L22 | Pax Magnifica, Bellum Gloriosum | riderzy i decyzje kart kończą się przed pominięciem | pominięcie jest natychmiastowe, więc riderzy nie rozstrzygają się w tej fazie | `A/pax-magnifica-bellum-gloriosum/2` |  |
| L23 | Pax Magnifica, Bellum Gloriosum | jedno Ceasefire na dającego | dający może oddać wszystkie swoje Ceasefire jednemu odbiorcy | `A/pax-magnifica-bellum-gloriosum/3` |  |
| L24 | Preservation of Historical Sites | planeta z Nano-Forge liczy się raz | planeta jest legendarna i ma załącznik, więc płaci 4 | `A/preservation-of-historical-sites/4` |  |
| L25 | Affirmation of Divine Right | punkt Custodians nie może być zdobyty drugi raz w grze | każde odrzucenie płaci punkt ponownie, więc prawo zagrane i odrzucone drugi raz płaci dwa razy | `A/affirmation-of-divine-right/3` |  |
| L26 | Ghost Squad | gdy efekt dotyka kilku twoich planet, ty wybierasz planetę, która dostaje piechotę | trigger leci per planeta, więc planetę ustala commitment, a ty wybierasz tylko okno | `C_action_cards/ghost-squad/5` |  |
| L27 | Tactical Bombardment | Bunker -4 nie działa, Assail +1 działa | modyfikator Bunkera działa, bo dotyczy rzutów bombardowania (tirules `C_action_cards.md`:41) | `C_action_cards/tactical-bombardment/6` |  |
| L28 | Demilitarized Zone | jednostki każdego gracza schodzą, a współistniejące trzymają właściciela | ruszają się tylko jednostki eksplorującego, obce zostają | `C_exploration_cards/demilitarized-zone/3` |  |
| L29 | Demilitarized Zone | struktura bez innej twojej planety wraca do rezerw | struktura, której nie da się postawić, zostaje na planecie | `C_exploration_cards/demilitarized-zone/6` |  |
| L30 | Abandoned Warehouses | załącznik może zrobić planetę przemysłową | liczy się tylko nadruk, a żaden załącznik PAX nie dodaje cechy, więc klauzula jest martwa | `C_exploration_cards/abandoned-warehouses/3` |  |
| L31 | Adapt New Strategies | skopiowana technologia trzyma kolor skopiowanej karty | technologia skopiowana Valefarem nie ma własnego koloru, więc nigdy nie pasuje | `C_objectives/adapt-new-strategies/2` |  |
| L32 | Demonstrate Your Power | liczba okrętów czytana jest na koniec walki | liczba czytana jest przy zdobywaniu celu, po efektach walki | `C_objectives/demonstrate-your-power/2` |  |
| L33 | Demonstrate Your Power | dwa cele spełnione w jednej walce są oba oferowane, a jeden zamyka drugi | silnik oferuje je w jednej kolejności i pierwszy zdobyty zamyka resztę, albo tylko jeden jest kiedykolwiek oferowany | `C_objectives/demonstrate-your-power/3` |  |
| L34 | Diversify Research | pseudo-planety (ocean, relikt) nigdy się nie liczą | pseudo-planeta jest planetą i liczy się, gdy ma cechę lub specjalność (część o współistnieniu jest oficjalna, `R_coexistence.md`:36) | `C_objectives/diversify-research/2` |  |
| L35 | Diversify Research | załączniki dodają cechy | liczy się tylko nadruk (brak źródła, a w PAX i tak nieosiągalne) | `C_objectives/diversify-research/3` |  |
| L36 | Engineer a Marvel | dom wyeliminowanego gracza nadal liczy się do sąsiedztwa | dom wyeliminowanego nie jest już domem dla tej karty | `C_objectives/engineer-a-marvel/1` |  |
| L37 | Fuel the War Machine | drugi dok w już policzonym systemie nic nie dodaje | karta liczy doki, nie systemy, więc 3 doki w 2 nieprzyległych systemach wystarczą | `C_objectives/fuel-the-war-machine/1` |  |
| L38 | Master the Sciences | pseudo-planety nigdy się nie liczą | ocean i relikt to planety i się liczą | `C_objectives/master-the-sciences/2` |  |
| L39 | Unveil Flagship | flagowiec i myśliwce czytane są na koniec walki | liczba czytana jest przy zdobywaniu celu | `C_objectives/unveil-flagship/1` |  |
| L40 | I48S | 2 usunięte piechoty muszą pochodzić z jednego obszaru | jedna z planety i jedna z przestrzeni, bo obie są "in the active system" | `C_leaders/i48s/2` |  |
| L41 | 2RAM | klauzula pokonuje zakaz bombardowania i jednostkę z wyłączonymi umiejętnościami (Entropic Scar, Quietus) | Quietus usuwa umiejętność (tirules `F_rebellion.md`:45, `R_abilities.md`:78), więc nic nie jest "prevented", a dwa "cannot" się zderzają | `C_leaders/2ram/2` |  |
| L42 | Darktalon Treilla | czyszczona po rozstrzygnięciu akcji, limit zdjęty do końca rundy | karta leży w grze i jest czyszczona na koniec rundy, jak napisano (`R_leaders.md` jest ogólne, ale PAX stawia tekst karty pierwszy) | `C_leaders/darktalon-treilla/1` |  |
| L43 | Darktalon Treilla | 2 tokeny są brane (i można je połączyć) przed powrotem limitu floty | czyszczenie i limit sprawdzane są najpierw, a nadmiar okrętów schodzi, zanim tokeny istnieją | `C_leaders/darktalon-treilla/2` |  |
| L44 | Ggrocuto Rinn | usunięcie tylko z planety w sąsiednim systemie | siły lądowe z przestrzeni tego systemu też są "from a system adjacent to that planet" | `C_leaders/ggrocuto-rinn/4` |  |
| L45 | Elder Qanoj | rusza się tylko siła lądowa, nie dowolna jednostka | karta mówi "units", więc struktura z planety też mogłaby się ruszyć (zawężenie pochodzi z `[U]` w linii 216, nie z karty) | `C_leaders/elder-qanoj/2` |  |
| L46 | Elder Qanoj | cel musi już mieć siły lądowe innego gracza | postawienie na pustej planecie, bo karta nie stawia warunku na cel | `C_leaders/elder-qanoj/3` |  |
| L47 | Sai Seravus | okręt bez pojemności też uruchamia, a myśliwce potrzebują pojemności gdzie indziej | przeniesiony tekst oficjalny daje 1 myśliwiec "for each ship with capacity" (`F_creuss.md#Sai Seravus`), a "with that ship" zakłada pojemność na nim | `C_leaders/sai-seravus/6` |  |
| L48 | Sai Seravus | pozwolenie na ruch trwa tę akcję taktyczną | karta nie ustala czasu, więc pozwolenie może być stałe albo na ruch | `C_leaders/sai-seravus/7` |  |
| L49 | S'ula Mentarion | każda część brana jest tylko, gdy przeciwnik ją ma | "if able" obejmuje całe przekazanie, więc sama nota bez karty akcji nie wystarcza | `C_leaders/s-ula-mentarion/3` |  |
| L50 | Magmus | supernowa z Prototype War Sun liczy się do pojemności | ten system jest supernową tylko "as if" dla efektu PWS (`black_spectrum.json`:173), więc Magmus nie powinien go widzieć | `C_leaders/magmus/4` |  |
| L51 | Rickar Rickani | klauzula flagowca nie dodaje do +2 za lokalizację | dwie osobne klauzule, więc +4 dla flagowca walczącego z tym graczem w takim systemie; tekst "one +2 per system" dotyczy tylko warunków lokalizacji | `C_leaders/rickar-rickani/2` |  |
| L52 | T'ro | przy 0 tokenach floty gracz nic nie usuwa i nadal zdejmuje token | wymiana potrzebuje co najmniej 1 piechoty, więc przy 0 alternatywy nie da się użyć | `C_leaders/t-ro/3` |  |
| L53 | Sh'val Harbinger | obrońca rozdziela trafienia od razu, razem z SUSTAIN DAMAGE | trafienia czekają na normalny krok Assign Hits inwazji (albo są rozdzielane per planeta) | `C_leaders/sh-val-harbinger/4` |  |
| L54 | Sh'val Harbinger | trafienia można rozłożyć na siły lądowe kilku planet | trafienia idą na siły lądowe atakowanej planety, jak w inwazji | `C_leaders/sh-val-harbinger/6` |  |
| L55 | Sh'val Harbinger ⚠️ | gracz N'orr wybiera, który przeciwnik jest "the defender", gdy dwóch ma siły lądowe | aktywny gracz jest jedynym atakującym, więc "defender" może znaczyć każdego innego gracza w systemie (trafienia dla każdego) albo właściciela planety | `C_leaders.md:390` |  |
| L56 | Political Secret | przy dwóch dających limit to 3 planety każdemu | 3 wyczerpane planety łącznie, bo każda karta ogranicza ten sam głos | `political-secret/3` |  |
| L57 | Political Secret | wstrzymanie się wydaje notę | wstrzymanie się to nie głosowanie (`SOURCE_absol_faq.md`:43-45), więc nota zostaje na później | `political-secret/6` |  |
| L58 | Creuss Iff | token tunelu Creuss liczy się jako tunel | tylko nadrukowane tunele, bo token to osobny komponent, który można ruszać i odrzucać (`R_entropic_scars.md`:19-22) | `creuss-iff/7` |  |
| L59 | Gift of Prescience | nota dostana w trakcie fazy akcji stawia "0" od razu | trigger już minął w tej rundzie, więc postawienie czeka | `gift-of-prescience/5` |  |
| L60 | Gift of Prescience | token rusza się, nawet gdy Naalu postawiło go w tej rundzie | Telepathic Naalu zużyło jedyny token w tej rundzie, więc postawienie posiadacza zawodzi | `gift-of-prescience/8` |  |
| L61 | Military Support | klauzula primary jest przypięta do okna deklaracji karty strategii | primary wykonuje się w akcji strategicznej gracza Sol, nie przy deklaracji; nazwa okna pochodzi z `docs/rules/R67.md`:544, nie z karty | `military-support/2` |  |
| L62 | Military Support | bez kontrolowanej planety noty nie da się zagrać | zagrać i nic nie rozstrzygnąć, jak pozwalają `political-favor/6` i `trade-convoys/6` | `military-support/5` |  |
| L63 | Political Favor | postawiony okręt musi być poza aktywnym systemem | "any system" obejmuje też aktywny system | `political-favor/4` |  |
| L64 | Political Favor | notę można zagrać bez doku kosmicznego | brak legalnego celu oznacza brak zagrania (`military-support/5` i `promise-of-protection/6` mówią odwrotnie dla swoich kart) | `political-favor/6` |  |
| L65 | Promise of Protection | posiadacz wskazuje okręt Mentak do usunięcia | gracz Mentak wybiera, który z jego okrętów ginie | `promise-of-protection/4` |  |
| L66 | Promise of Protection | nie da się zagrać bez krążownika lub niszczyciela na planszy | zagrana nota po prostu nic nie robi, ten sam spór co przy `military-support/5` | `promise-of-protection/6` |  |
| L67 | Spy Net | Yssaril potrzebuje co najmniej 2 kart akcji | pokazać, co ma (1), i pozwolić posiadaczowi wziąć | `spy-net/4` |  |
| L68 | Spy Net | dwie kopie jednej karty liczą się jako dwie karty | dwie kopie to jedna karta do pokazania | `spy-net/7` |  |
| L69 | Strike Wing Ambuscade | kość jest dozwolona, gdy silnik nie zna kontrolera celu | bez znanego kontrolera warunku nie da się pokazać, więc kość odpada | `strike-wing-ambuscade/3` |  |
| L70 | Trade Convoys | obniżka kończy się z tą produkcją (koniec akcji taktycznej albo koniec produkcji karty) | obniżka trwa cały krok produkcji, także późniejsze zamówienie | `trade-convoys/4` |  |
| L71 | Trade Convoys | jeśli nic nie wyprodukowano, koniec akcji i tak czyści efekt | efekt nigdy nie startuje, więc nie ma czego czyścić | `trade-convoys/5` |  |
| L72 | Trade Convoys | obniżka 0 to legalne zagranie | zagranie bez efektu jest niedozwolone, odwrotnie niż mówi ten punkt i jak przy `military-support/5` | `trade-convoys/6` |  |
| L73 | JR-XS455-0 | postawiona struktura nie może być Plenary Orbital | Plenary to struktura w rezerwach właściciela (`SOURCE_absol_faq.md`:69-72), więc "place a structure" może ją postawić | `jr-xs455-o/3` |  |
| L74 | Quantumcore | gdy Siphon przesuwa kartę, nowy posiadacz dostaje technologię ponownie | technologia jest brana raz, przy pierwszym wzięciu reliktu, a przesunięcie karty nie powtarza klauzuli | `quantumcore/1` |  |
| L75 | Quantumcore | siły lądowe wrócone do przestrzeni nie mogą być commitowane ponownie w tej inwazji | są w przestrzeni w trakcie inwazji i można je commitować ponownie | `quantumcore/4` |  |
| L76 | Crown of Emphidia | własna eksploracja reliktu może dać Tomb i purge w tej samej rundzie | Tomb podłącza się po rozstrzygnięciu eksploracji, więc purge wypada w następnej rundzie | `the-crown-of-emphidia/5` |  |
| L77 | Crown of Thalnos | trafienia 1-4 przeciwnika to trafienia w walce kosmicznej, więc Shields Holding je anuluje | to trafienia z karty, nie z jednostek, więc Shields Holding nie działa | `the-crown-of-thalnos/4` |  |
| L78 | Sarween Tools | grant produkcji z karty strategii może użyć wyczerpania, a darmowy grant z karty nie może | liczy się każde użycie PRODUCTION doku albo tylko krok produkcji akcji taktycznej | `sarween-tools/4` |  |
| L79 | Sarween Tools | wyczerpanie płaci się raz za każde użycie PRODUCTION | raz na krok produkcji albo na turę | `sarween-tools/5` |  |
| L80 | Gravity Drive | warunek spełnia okręt, który zaczął albo skończył w takim systemie | liczy się tylko przejście i wyjście, więc okręt, który wchodzi do systemu z tunelem i staje, nie odświeża karty | `gravity-drive/3` |  |
| L81 | Transit Diodes | planeta walki nigdy nie jest legalnym celem ("one other planet") | postawić je z powrotem na planecie walki, bo to planeta, którą kontrolujesz, ze strukturą | `transit-diodes/3` |  |
| L82 | Scanlink Drone Network | dodatkowa karta pochodzi z tej samej talii co pierwsza karta planety | nic nie mówi, skąd dobierana jest dodatkowa karta | `scanlink-drone-network/2` |  |
| L83 | Scanlink Drone Network | brak opłaty, gdy inne pozwolenie już daje dodatkowy dobór | każde pozwolenie jest osobne, więc opłatę i tak się płaci | `scanlink-drone-network/3` |  |
| L84 | Psychoarchaeology | umiejętność jest oferowana także, gdy technologia jest już odświeżona | brak wyczerpanej technologii oznacza brak oferty | `psychoarchaeology/5` |  |
| L85 | Predictive Intelligence | bez struktury nie ma oferty | oferować okno i dać 0 głosów | `predictive-intelligence/2` |  |
| L86 | Sling Relay | zasady produkcji systemu docelowego (blokada, pojemność) nadal działają | to postawienie, nie produkcja, więc blokada i pojemność nie działają | `sling-relay/2` |  |
| L87 | Integrated Economy | żaden okręt nie może być postawiony w sąsiednim systemie, gdzie są obce okręty | karta stawia jednostkę w systemie docelowym, a nie produkuje tam, więc blokada nie działa | `integrated-economy/6` |  |
| L88 | Fleet Logistics | ACTION nigdy nie rusza myśliwca | myśliwiec jest okrętem, a karta nie ogranicza typu | `fleet-logistics/7` |  |
| L89 | Super Dreadnought II | odświeżenie Hyper Metabolism kosztuje 2 influencji albo oferta się nie pojawia | odświeżenie następuje, a ograniczenie Hyper Metabolism blokuje je potem, więc oferta nie jest potrzebna | `super-dreadnought-ii/4` |  |
| L90 | Advanced Carrier II | "moves through" wyklucza system startu i celu | system docelowy też jest przemierzany | `advanced-carrier-ii/2` |  |
| L91 | Prototype War Sun II | akcja komponentu trwa do końca tury | akcja to efekt własny akcji komponentu, a walka, którą zaczyna, ją kończy, co mówi `C_units.md`:112 | `prototype-war-sun-ii/3` |  |
| L92 | Bioplasmosis | ACTION używa sąsiedztwa tuneli i nigdy nie stawia w przestrzeni | sąsiedztwo to nadruk mapy, a tunele nie są "adjacent systems" | `bioplasmosis/3` |  |
| L93 | Yin Spinner | cel zapłaty decyduje o użyciu towarów | klauzula zamienia towary tylko na tę zapłatę, a osobnej bramy nie ma | `yin-spinner/3` |  |
| L94 | L4 Disruptors | liczą się tylko towary zapłacone jako koszt, a podarunek i towary użyte jako dobra nie | każde wydanie 2 towarów, także podarunek, uruchamia | `l4-disruptors/1` |  |
| L95 | L4 Disruptors | dwa wydania po 1 towarze nie uruchamiają | suma wydana w jednym oknie jest sumowana | `l4-disruptors/2` |  |
| L96 | Inheritance Systems | ulepszenia jednostek są wykluczone, a technologia jest kopiowana | ulepszenie jednostki to technologia niefrakcyjna (`R_technology.md`), więc można je wziąć | `inheritance-systems/4` |  |
| L97 | Inheritance Systems | umiejętność czyta poprzedniego kontrolera w oknie Planet Control Gained | karta mówi tylko, czyje struktury są na planecie, a to jest prawdą też po inwazji | `inheritance-systems/5` |  |
| L98 | Hegemonic Trade Policy | zamiana trwa tę akcję taktyczną (albo turę) | zamiana dotyczy tylko tego jednego zamówienia produkcji | `hegemonic-trade-policy/2` |  |
| L99 | Magmus Reactor | klauzula towarowa jest oferowana raz na akcję | raz na postawienie | `magmus-reactor/2` |  |
| L100 | Aerie Hololattice | pozwolenie to oferta dla wskazanego gracza na tę akcję taktyczną | stałe pozwolenie bez okna | `aerie-hololattice/3` |  |
| L101 | Aerie Hololattice | daną PRODUCTION 1 można użyć, gdy planeta jest wyczerpana | planeta musi być gotowa, by użyć przyznanej umiejętności | `aerie-hololattice/5` |  |
| L102 | Integrated Economy ⚠️ | siła lądowa postawiona w sąsiednim systemie trafia na kontrolowaną planetę | karta wymienia tylko system, więc jednostka mogłaby iść do przestrzeni albo postawienie byłoby nielegalne bez kontrolowanej planety | `C_technology.md:225` |  |
| L103 | Super Dreadnought II | planeta liczy się tylko, gdy zabrano ją innemu graczowi | przejęcie pustej planety po zniszczeniu sił lądowych też się liczy | `super-dreadnought-ii/2` |  |
| L104 | Super Dreadnought II | co najmniej jedna planeta musi być zdobyta | 0 zdobytych spełnia porównanie albo klauzula po prostu nie może zadziałać | `super-dreadnought-ii/3` |  |
| L105 | Advanced Carrier II | "moves through" to tylko systemy pośrednie | system docelowy liczy się jako przemierzony | `advanced-carrier-ii/1` |  |
| L106 | Prototype War Sun II | wybrany system nie może już być supernową | prawdziwą supernową można wybrać, bo karta wyklucza tylko Mecatol Rex | `prototype-war-sun-ii/5` |  |
| L107 | Letani Behemoth | zakaz obejmuje każdego producenta, który liczy się jako dok | tylko jednostki o własnym typie dok, więc Plenary, które tylko się za dok liczy, mogłoby go wyprodukować | `letani-behemoth/2` |  |
| L108 | Moll Terminus | Moll w przestrzeni też blokuje, na każdej planecie systemu | umiejętność działa tylko ze swojej planety i tylko tam | `moll-terminus/2` |  |
| L109 | Moll Terminus | każda kwalifikująca planeta daje własne 2 towary | jedno zdobycie na inwazję, niezależnie od liczby planet | `moll-terminus/3` |  |
| L110 | Moyin's Ashes | cięcie 1 influencji obejmuje też dodatkową influencję z DEPLOY | cięcie dotyczy tylko bazowego kosztu INDOCTRINATION | `moyin-s-ashes/6` |  |
| L111 | Reclaimer | każdy mech Reclaimer podejmuje własny wybór piechoty | jeden wybór dla gracza, niezależnie od liczby mechów | `reclaimer/2` |  |
| L112 | Valkyrie Exoskeleton | wyjątek kończy się z krokiem inwazji albo produkcji i wymaga okrętów właściciela | "after invasion" to koniec całej akcji taktycznej | `valkyrie-exoskeleton/4` |  |
| L113 | Assail | pionkowany gracz wybiera, które pojedyncze okręty giną | ten, kto wybiera typ, wybiera też pojedyncze okręty | `assail/2` |  |
| L114 | Plots Within Plots | obcy sekret zdobyty w ten sposób liczy się jako zdobyty | brak punktu i brak zużycia limitu, więc nie jest "scored" dla efektów liczących zdobyte sekrety | `o-plots-within-plots/5` |  |
| L115 | Viper EX-23 | dom każdego gracza liczy się jako dom, także wyeliminowanego | "home" to dom Firmamentu albo tylko domy żywych graczy | `o-viper-ex23/3` |  |
| L116 | The Sowing | współdzielony sekret liczy się raz | liczyć per inny gracz, więc sekret dzielony z dwoma daje 2 towary | `o-the-sowing/2` |  |
| L117 | The Sowing | obcy sekret zdobyty przez Plots Within Plots się liczy | klauzula znaczy twoje własne zdobyte sekrety | `o-the-sowing/3` |  |
| L118 | The Reaping | tokeny na zakrytych kartach też się liczą | zakryta karta nie ma pionkowanego gracza (`x-marionettes/2`), więc te tokeny by nie liczyły | `x-the-reaping/3` |  |

## Bez źródła (⚠️ ASSUMPTION)

- `C_agendas/research-grant-reallocation/3`: patrz H20.
- `C_agendas/minister-of-policy/2`: patrz L14.
- `C_agendas/search-warrant/5`: patrz L16.
- `docs/rules_pax/C_leaders.md:390`, Sh'val i "the defender": patrz L55.
- `docs/rules_pax/C_technology.md:225`, Integrated Economy i miejsce siły lądowej: patrz L102.
- `docs/rules_pax/F_firmament.md:45`, `enervate/4` i kolejność akcji pionkowanych graczy (T-0201): patrz H45. Punkt jest `[C?]`, więc nie obowiązuje.
- Słabsze, cytują tylko kartę: `demilitarized-zone/5`, `freelancers/5`, `become-the-gatekeeper/3`, `develop-weaponry/2`, `foster-cohesion/4`, `learn-the-secrets-of-the-cosmos/4`, `strengthen-bonds/2`. Z nich tylko `freelancers/3` (H28) opiera się na czymś, czego karta nie mówi.

## Liczniki

- Sprzeczności: 16 (K1..K16).
- Częste w grze: 47 (H1..H47), w tym H29 zbiera 8 wierszy o "outside of your home system".
- Rzadkie: 118 (L1..L118), razem z dwoma wierszami-założeniami (L55, L102), które w raw są wierszami tabeli.
- Poza listami, bo zdecydowane 2026-12-08: `research-grant-reallocation/2`, `confusing-legal-text/4`, `wormhole-reconstruction/2`, `seethe/1`, `x-89-bacterial-weapon/3`, plus dwa konflikty o wormhole i X-89.

Liczę wiersze tabel, nie tabelki podsumowań w raw, bo te różnią się o kilka pozycji H (plik B podaje 21 H, a wierszy z H jest tam 18).
