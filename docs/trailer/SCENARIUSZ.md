# Trailer — scenariusz i napisy

> Materiał dla grupy (user decision 2026-12-08): montaż w DaVinci Resolve, ~4:46, premiera bety 25 grudnia.
> Napisy są po polsku i do dowolnej zmiany — edytuj kolumnę „Napis” wprost w tym pliku.
> Ujęcia nagrywają skrypty (Playwright) z zapisów gier + God-Mode; nazwa pliku klipu = numer ujęcia
> (numery zostają, nawet gdy kolejność w tabeli się zmienia).

## Frakcje w trailerze

| Frakcja | Po co jest w trailerze |
|---|---|
| The Embers of Muaat | bohater Nova Seed (supernowa), Star Forge, Prototype War Sun — twarz trailera |
| The Firmament / The Obsidian | jedna frakcja z dwiema twarzami: Firmament na początku, glitch zdradza Obsidian; The Blade's Orchestra odwraca system i spiski |
| The Ghosts of Creuss | bohater Singularity Reactor — dwa systemy zamieniają się miejscami |
| The Barony of Letnev | bohater Void Transference — cienie floty wychodzą z ciemności |
| The L1Z1X Mindnet | bohater Dark Space Navigation — czerwone oko, drednoty rozdzierają przestrzeń |
| The Mahact Gene-Sorcerers | bohater Airo Shir Aur — Benediction: genowy sigil chwyta flotę, łańcuch wciąga ją do bitwy, ogniwa zamykają system |

## Muzyka — Two Steps From Hell, „Victory”

Plik: `trailer-out/Two Steps From Hell - Victory.mp4` (5:28), audio wyciągnięte do `trailer-out/victory.wav`.
Mapa głośności utworu (RMS na sekundę, ffmpeg `astats`):

| Czas w utworze | Co się dzieje | Głośność |
|---|---|---|
| 0:00–0:15 | ciche intro | ok. −26 dB |
| 0:15–0:31 | narastanie | ok. −22 dB |
| **0:32** | **pierwsze uderzenie** | skok do −11 dB |
| 1:03 | podbicie (pełna orkiestra) | −9 dB, potem równo −8 dB do 3:12 |
| **3:13–3:43** | **oddech** — wyraźne przycichnięcie, powolne narastanie | −13 → −8 dB |
| **3:44–4:48** | **finałowa kulminacja** | −7 dB |
| **4:49** | nagłe cięcie do cichego outra | −26 dB |
| 5:05–5:20 | wyciszenie do zera | |

**Cięcie utworu:** utwór 0:00–2:40 → **cięcie** → utwór 3:13–5:20. Na trailerze cięcie wypada w 2:40.
Miejsce cięcia dopracować w Resolve na ucho (koniec frazy w okolicy 2:37–2:42 utworu, przenikanie 1–2 s).

| Trailer | Utwór | Część |
|---|---|---|
| 0:00–0:32 | 0:00–0:32 | Akt I — cisza (intro + narastanie) |
| 0:32–1:20 | 0:32–1:20 | Akt II — pretendenci (start na pierwszym uderzeniu) |
| 1:20–2:40 | 1:20–2:40 | Akt III — imperium i wojna |
| 2:40–3:11 | 3:13–3:44 | Akt IV — słowo (oddech w muzyce) |
| 3:11–4:15 | 3:44–4:48 | Akt V — bohaterowie (kulminacja) |
| 4:15–4:46 | 4:48–5:19 | Finał — tytuł, PAX, premiera bety i adres strony na cichym outrze (utwór sam wygasa do 5:20) |

## Ujęcia

| # | Czas | Ujęcie | Napis |
|---|---|---|---|
| **AKT I — CISZA** | | | |
| L1 | 0:00–0:05 | Czerń, logo studia (plik od użytkownika, PNG z przezroczystością), powolne pojawienie i zanik | „Projekt studia ADEPTUS RETARDES” |
| L2 | 0:05–0:10 | Czerń, logo SKN Jugosławia (plik od użytkownika), powolne pojawienie i zanik | „Projekt współfinansowany ze środków SKN Jugosławia” |
| 02 | 0:10–0:16 | Ekran startowy aplikacji: rozbłysk warpu, pierścień, wyłania się napis „Custodian Engine” (logo aplikacji, w jej własnym stylu — bez dodatkowego napisu) | *(brak — logo jest napisem)* |
| 03 | 0:16–0:23 | Ładowanie mapy — skan galaktyki (muzyka zaczyna narastać) | „Imperium Lazaxów upadło.” |
| 04 | 0:23–0:32 | Powolny przelot kamery nad pełną mapą, kończy na Mecatol Rex dokładnie przed uderzeniem | „Od trzech tysięcy lat tron stoi pusty. Galaktyka czeka na nowego Imperatora.” |
| **AKT II — PRETENDENCI** | | | |
| 05 | 0:32–0:40 | **Na uderzeniu:** wybór frakcji Muaat — postać wyłania się z rozmycia, cytat | „Jedni przyniosą ogień gwiazd.” |
| 06 | 0:40–0:50 | Firmament — portret, cytat; obraz glitchuje i przechodzi w lore Obsidian w piśmie Lazaxów, które się odszyfrowuje | „Inni nie są tym, za kogo się podają.” |
| 07 | 0:50–0:55 | Mahact — portret | *(brak, szybkie cięcie)* |
| 08 | 0:55–1:00 | Creuss — portret | *(brak, szybkie cięcie)* |
| 09 | 1:00–1:05 | Letnev — portret (podbicie orkiestry w 1:03) | *(brak, szybkie cięcie)* |
| 10 | 1:05–1:10 | L1Z1X — portret | *(brak, szybkie cięcie)* |
| 11 | 1:10–1:20 | Ekran otwarcia gry: kronika się przewija, rząd kart graczy | „Wielu pretendentów. Jeden tron.” |
| **AKT III — IMPERIUM I WOJNA** | | | |
| 12 | 1:20–1:25 | Wybór kart strategii | „Każda decyzja ma swoją cenę.” |
| 34 | 1:25–1:33 | Drzewko technologii: badanie technologii, ścieżki kolorów zapalają się, przejazd po drzewku | „Rozwijaj technologie.” |
| 35 | 1:33–1:39 | Produkcja: okno produkcji, nowe okręty wchodzą na planszę | „Buduj flotę.” |
| 13 | 1:39–1:42 | Przejście fazy — pasek przez ekran | *(brak)* |
| 14 | 1:42–1:50 | Duża flota Muaat leci przez pełną mapę, ślady silników, kamera prowadzi | *(brak)* |
| 15 | 1:50–1:55 | Star Forge w grze: rdzeń War Suna, wykute okręty | „Wykuj potęgę.” |
| 36 | 1:55–2:03 | Eksploracja planety i odkrycie reliktu (zbieżność, rozdarcie, błysk, materializacja) | „Odkrywaj zapomniane relikty.” |
| 16 | 2:03–2:24 | **Duża bitwa w kosmosie**: pełne floty po obu stronach (War Sun, drednoty, krążowniki, myśliwce), kilka rund — wiązki, rakiety, osłony, wraki, strzał Prototype War Sun, zwycięstwo | „Wypal przeciwnika.” |
| 17 | 2:24–2:30 | Fizyczne kości d10 na scenie 3D, zbliżenie | „Plany układa się latami. Ale to w ogniu bitwy są weryfikowane.” |
| 18 | 2:30–2:40 | Inwazja: lądowanie, kurz, walka naziemna, przejęcie planety | „Zajmij jego światy.” |
| **AKT IV — SŁOWO** (cięcie muzyki, oddech) | | | |
| 27 | 2:40–2:56 | Rada Galaktyczna — głosowanie nad agendą, powoli | „Wojny wygrywają sojusze.” |
| 28 | 2:56–3:04 | Licznik punktów zwycięstwa rośnie | „Każde zwycięstwo to krok bliżej tronu.” |
| 19 | 3:04–3:11 | Czerń, muzyka narasta | „A gdy słowa nie wystarczą…” |
| **AKT V — BOHATEROWIE** (kulminacja) | | | |
| 20 | 3:11–3:21 | **Na uderzeniu: Muaat — Nova Seed**: portret na cały ekran, potem supernowa na pełnej mapie | „…budzą się bohaterowie.” |
| 21 | 3:21–3:29 | Mahact — Benediction: portret, sigil chwyta flotę, łańcuch, ogniwa zamykają system | *(brak)* |
| 22 | 3:29–3:37 | Creuss — Singularity Reactor: portret, dwa systemy zamieniają się miejscami | *(brak)* |
| 23 | 3:37–3:43 | Letnev — Void Transference: portret, cienie floty | *(brak)* |
| 24 | 3:43–3:49 | L1Z1X — Dark Space Navigation: portret, czerwone oko | *(brak)* |
| 25 | 3:49–3:59 | Firmament — The Blade's Orchestra: system się odwraca, spiski wychodzą na jaw, Obsidian odsłania twarz | „Sojusznicy okazują się wrogami.” |
| 26 | 3:59–4:07 | Stellar Converter: wiązki zgniatają planetę, rozbłysk, pierścień gruzu | „A nawet najtrwalsze pakty upadają, gdy płoną całe światy.” |
| 29 | 4:07–4:15 | Ekran zwycięstwa: podium, portret zwycięzcy — ostatnie uderzenie kulminacji | „Tylko jeden może zasiąść na tronie.” |
| **FINAŁ** (ciche outro) | | | |
| 30 | 4:15–4:25 | Plansza tytułowa | „PAX MAGNIFICA BELLUM GLORIOSUM” |
| 33 | 4:25–4:33 | Wariant PAX: powolny przejazd przez karty PAX — **bez odznak źródła (ABS / BSP) w kadrze** | „PAX 1.0 — 60 agend · 47 technologii · 25 reliktów · 22 przywódców” |
| 31 | 4:33–4:39 | Data premiery | „PREMIERA BETY — 25 GRUDNIA” |
| 32 | 4:39–4:46 | Adres strony, wyciszenie do zera | „<adres strony — do uzupełnienia>” |

## Zasady jakości

- Trailer to prezentacja gry: każde ujęcie pokazuje prawdziwą grę (pełna mapa, panele, okna), nie strony deweloperskie.
- Klipy ze stron deweloperskich (T-0247) wchodzą tylko jako krótkie zbliżenia i tylko gdy wyglądają dobrze; brzydki klip wypada.
- Każdy klip jest oglądany klatka po klatce przed wejściem na timeline. Błąd animacji = poprawka w grze, potem nowe nagranie.

## Następny krok

T-0247: zbliżenia animacji ze stron deweloperskich. T-0250: wszystkie ujęcia z prawdziwej gry.
