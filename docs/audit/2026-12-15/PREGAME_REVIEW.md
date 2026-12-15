# Pre-game style review (T-0606)

Date: 2026-12-15. Reviewer: orchestrator (Opus). Source: T-0605 gallery `fuzz_reports/shell/shots/` - 20 screens x 1280 / 1366 / 1920 (60 shots, 0 automated findings). Read in full at 1366 (all 20), plus 1280 (menu, lobby room) and 1920 (menu-pax, lobby creator).

The automated checks are clean, so every item below is a visual or consistency verdict. The pages are not broken. They look like five different apps: three display typefaces, two accent colours for "selected", three header bars, and pages that sit either straight on the artwork or on flat black.

## Style spec

One frame for every pre-game screen except the main menu hero (the menu keeps its transmission layout, T-0538/T-0601, and only adopts the type, colour and button rules).

### Page frame (`ds/PageFrame`, new - T-0607)

| Part | Rule | Token |
|---|---|---|
| Background | One treatment everywhere: the menu artwork (`main_menu.jpg`) under a dark scrim, so the art reads as mood and never competes with content. No page on flat black (Rules, Components, Round, News today), no page on raw art (lobby browser, creator, Milty preview today). | new `--pg-scrim: linear-gradient(rgb(11 11 12 / 0.86), rgb(11 11 12 / 0.94))` over `--ds-page` |
| Content width | `min(1240px, 100% - 2 x gutter)`, centred. Lobby room / Milty draft table may use the full width (three columns). | new `--pg-max: 1240px` |
| Gutter | 24 px at <= 1366, 32 px above. | `--ds-space-lg` / `--ds-space-xl` |
| Header bar | One bar, 64 px high, `--ds-deck` at 0.92 with a 1 px bottom rule `--ds-h14` (not the orange rule on public pages today). Left: back link `<- Main menu` (text button, never a boxed button). After back: page title. Right: page actions (tabs for the public pages, Listed/Invite/Copy for the lobby, settings + sound icons). The same bar on Rules, Components, Codex, Round, News, Play (lobby browser), Create lobby, Milty preview, lobby room. | new `--pg-header-h: 64px` |
| Page title | Display font, uppercase, `--ds-h3` (22 px), `--ds-ink-hi`, letter-spacing 0.04em, in the header bar (left, after back) - not as a separate heading below the bar and never on the right (Rules today). | `--ds-font-display`, `--ds-h3` |
| Section heading | Display font, uppercase, `--ds-fz-sm` (14 px), weight 700, letter-spacing 0.08em, `--ds-cta` gold (the Codex "FACTION ABILITIES" style). Card / panel titles: display font, `--ds-h5` (16 px), `--ds-ink-hi`. | `--ds-font-display`, `--ds-cta` |
| Field label | Text font, uppercase, `--ds-fz-xs` (12 px), weight 600, letter-spacing 0.06em, `--ds-ink-lo` (the creator's "POINTS" style). | `--ds-font-text`, `--ds-ink-lo` |
| Body | `--ds-font-text` (IBM Plex Sans), `--ds-fz-sm` (14 px) / `--ds-lh-sm`; long reading text (Rules, News, Round chapters) `--ds-fz-md` / `--ds-lh-lg`, max 72 ch. 12 px floor unchanged. | `--ds-font-text` |

### Typefaces

- **Display** = `--ds-font-display` (Slider) for page titles, section headings, card titles, faction names on tiles.
- **Ambroise Firmin** (the high-contrast serif) only for the logo and for faction quotes / chronicle prose. It is the main source of the "different app" feel today: lobby page titles ("Play", "Lobbies", "Create lobby", "Milty draft preview"), seat names, faction names on lobby tiles and Codex tiles, slice titles, slice-settings section headings all use it. Replace it with the display font everywhere else.
- **Handel Gothic** only for the main-menu nav items (kept, it is the menu's voice).
- Data (counts, values, addresses) `--ds-font-data`.

### Colour

- Selected / active / on = **gold**: active tab underline, active nav pill, segmented control selected, switch on, selected card edge - `--ds-cta` (fill `rgb(var(--ds-cta-rgb) / 0.18)`, edge `--ds-cta-edge`, ink `--ds-cta-hi`). Today Settings tabs, How-to-play nav, Rules search, Components nav, lobby Settings tab, slice-settings switch and number inputs are blue while creator segments are gold. New token `--ds-select: var(--ds-cta)` (with `--ds-select-rgb`), set on `PageFrame` and the menu modals; in-game keeps `--ds-accent`.
- Keyboard focus ring stays `--ds-accent` blue (2 px outline) - the one place blue remains, so focus is never confused with selection.
- Text: `--ds-ink-hi` titles/values, `--ds-ink` body, `--ds-ink-lo` labels/captions (floor). No grey-on-art captions: any text over artwork sits on a panel or the scrim.

### Surfaces

- Panel: `--ds-ground` at 0.88 over the scrim, 1 px `--ds-h14` edge, `--ds-radius-lg`, padding `--ds-space-lg`, the `--ds-bevel`. One panel style for creator sections, lobby columns, Rules index/content, Components lists, News entries, Round chapters.
- Card (faction tile, slice, lobby row, save row): `--ds-ground-2`, 1 px `--ds-h10`, hover edge `--ds-h28`, selected edge `--ds-select`.
- Modal (Settings, How to play, Load game, slice settings): existing `AppModal` frame; title bar 56 px; body scrolls with the `ds` `MoreBelowCue`; footer pinned when there are actions. Top/bottom margin >= 48 px at 768 px height.

### Buttons

| Level | Use | Look |
|---|---|---|
| Primary | one per screen: Play / Create lobby / Open lobby / Generate draft / Accept / Start game / Choose for seat | `--ds-cta` fill, `--ds-cta-ink`, `--ds-btn-h-lg` (42 px), `--ds-btn-radius`, display font uppercase 14 px |
| Secondary | Back, Reroll, Copy, Filters, Refresh, Try it, Load (per row) | `--ds-ground` fill, 1 px `--ds-h22`, `--ds-ink-hi`, `--ds-btn-h-md` |
| Text / link | `<- Main menu`, "Read the full chapter", "All saves" | no box, `--ds-ink` -> `--ds-ink-hi` on hover, underline on focus only |
| Filter chip | Codex / lobby faction filters, expansions, complexity | `--ds-btn-h-sm` (32 px), `--ds-radius-md` (not the 40 px capsule), selected = `--ds-select` fill/edge |

Disabled: 0.45 opacity plus a reason line under it (lobby Start game already does this).

### Spacing

`--ds-space-xs` 10 / `sm` 12 / `md` 16 / `lg` 20 / `xl` 32. Between panels `--ds-space-md`; inside a panel between fields `--ds-space-md`; header bar to first content `--ds-space-xl`.

## Findings

Owner: **T-0607** public pages (Rules, Components, Codex, Round, News) + `PageFrame` + tokens; **T-0608** main menu + Settings / How to play / Load game modals; **T-0609** lobby browser, creator, slice settings, Milty preview, lobby room, Milty lobby, faction preview modal (lobby).

| ID | Screen | Width | What is wrong | Fix | Owner |
|---|---|---|---|---|---|
| PG-01 | all pre-game | all | Three display typefaces mixed on one screen (Slider, Ambroise Firmin, Handel Gothic); lobby, creator, Milty and Codex tile names use Ambroise Firmin. | Typeface rules above. | T-0607 (rule + public pages), T-0608 (menu/modals), T-0609 (lobby) |
| PG-02 | all pre-game | all | "Selected" is blue on some screens, gold on others (Settings tabs, How-to-play nav, Rules search, Components nav, lobby Settings/Chat tab, slice-settings switch vs creator segments). | `--ds-select` gold; blue only for the focus ring. | T-0607 (token), T-0608, T-0609 |
| PG-03 | rules | all | No public-page tab bar (other public pages have one); title "RULES" on the right; 56 px header vs 64 px elsewhere. | `PageFrame` header: back, title left, shared tabs right. | T-0607 |
| PG-04 | rules | all | Empty content panel ("Select a topic...") fills 80 % of the screen; index rows are 45 px tall grey text. | Open the first topic (or an overview) by default; index rows 32 px, `--ds-ink`, selected gold edge. | T-0607 |
| PG-05 | library | all | Page title is a separate heading under the bar; lone "PAX 1.0" checkbox floats right on its own row; empty dashed detail panel until a faction is picked. | Title in the header; PAX toggle into the left rail head; pre-select the first item or a short empty state inside a panel. | T-0607 |
| PG-06 | round | all | Below the timeline panel the chapter text runs unframed on black: browser-default `h2` in grey IBM Plex Bold, bullets doubled ("• 1."). | Chapters in panels; section heading style; ordered list without bullets. | T-0607 |
| PG-07 | news | all | Browser-default ordered list: "1." numerals, underlined link headings in grey, no surfaces; date in body colour. | One card per entry: date as label (`--ds-ink-lo`, data font), title display font `--ds-ink-hi`, body text; no numerals; underline on hover/focus only. | T-0607 |
| PG-08 | codex gallery | all | Faction names in Ambroise Firmin with a light colour fringe; filter pills are 44 px capsules unlike every other filter; search box 32 px next to 44 px pills. | Display-font names; filter chips per spec; search the same height as the chips. | T-0607 |
| PG-09 | codex gallery | all | Sardakk tile carries a gold selection edge with nothing selected (SH-26, still present). | Selection edge only on `:focus-visible` / real selection. | T-0607 |
| PG-10 | codex Sol (+ lobby preview, shared component) | all | Right column mixes three faces: Ambroise Firmin "ABILITIES, TECHNOLOGY & GAME START", orange display faction name, gold section labels; ~60 px black strip under the panel; blue "Try it". | Column heading = section heading style; faction name `--ds-ink-hi` display; panel to the frame bottom; Try it = secondary. | T-0607 |
| PG-11 | rules, library, round, news, codex | all | Header: back link far left, tabs far right, empty middle (SH-23, still present); orange header rule only on public pages. | `PageFrame` header as specced. | T-0607 |
| PG-12 | menu | all | Nav captions (12 px grey) and disabled "Game history" sit straight on busy ship art, low contrast (SH-05, still present). | Soft dark gradient behind the whole right column (from the right edge, ~0.7); captions `--ds-ink`. | T-0608 |
| PG-13 | menu | all | Profile chip top-left over the portrait art in its own pill style (SH-04: code comment says top-right). | Pick the corner, put the chip on the panel surface, fix the comment. | T-0608 |
| PG-14 | menu | 1280, 1366 | The quote block sits on the portrait figure (Cabal: on the creature's body); readable only thanks to the haze. | Own soft scrim behind the block (radial, ~0.55) so any portrait reads; keep it bottom-left (T-0601). | T-0608 |
| PG-15 | menu | all | Transmission arrows return (user 2026-12-15, T-0611) and the quote fades in whole. | Style the T-0611 arrows as secondary icon buttons in the block; keep the fade. | T-0608 (after T-0611) |
| PG-16 | menu (scrolled) | 1920 | Below the fold: Learn tiles, "Your saga" (a ~600 px card with an empty middle when there are no moments) and the DLC tile are three panel styles. | One panel style; the saga card height follows its content. | T-0608 |
| PG-17 | settings modal | all | Blue tabs and blue number-input edges; otherwise fine. | Gold selection per PG-02. | T-0608 |
| PG-18 | how-to-play modal | 1366 | Chapter list cut at "16 Resources, influence &" with no cue; blue active row and blue callout bars next to gold buttons. | `MoreBelowCue` on the list; gold selection; callouts `--ds-h22` edge. | T-0608 |
| PG-19 | load-game modal | 1366 | Modal starts 16 px from the top and runs to the bottom edge; list cut with no cue; every row reads "Player p1, Player p2" with the same round - nothing tells saves apart. | 48 px margins and a cue; row = faction icons + VP + round/phase + relative time + file name (data font). | T-0608 |
| PG-20 | lobby browser | all | Own header: boxed "<- Main menu" button, "Play" in Ambroise Firmin; "Lobbies" in Ambroise Firmin; tabs and search straight on the art (SH-09, still present). | `PageFrame` header; list area in a panel. | T-0609 |
| PG-21 | lobby browser | 1366 | Empty sidebar bottom half and a large gap above "Join by address" (SH-11, still present); disabled "Connect" looks broken. | Sidebar panel ends with its content; Join row right under the list panel; Connect = secondary with a disabled reason. | T-0609 |
| PG-22 | lobby creator, creator-milty | all | No header bar: "Create lobby" is a 16 px Ambroise Firmin line with a colour fringe at the top-left. | `PageFrame` header (back, title); primary stays in the footer. | T-0609 |
| PG-23 | lobby creator | 1366 | The pinned action bar overlaps the last section: Speaker row (Random / Player 1..6) shows under the bar with its label hidden; Map cards' second line cut. | Body scrolls above the bar with a cue and the bar has its own row; or fit the creator at 768 px. | T-0609 |
| PG-24 | creator-milty | all | Faction count / Slice count are bare text inputs (no steppers, unlike Settings); "Milty slice settings" looks like an input, not a button; large empty block right of the Milty settings. | DS number input with -/+; slice settings = secondary button with a gear icon; grid without the empty column. | T-0609 |
| PG-25 | slice settings modal | all | Section headings in Ambroise Firmin; blue switch; body cut at "SLICE QUALITY" with no cue and no footer. | Section heading style; gold switch; `MoreBelowCue`; footer "Done". | T-0609 |
| PG-26 | milty preview | all | Title in Ambroise Firmin straight on the art; no header/back; Accept / Back not visible above the fold at 1366. | `PageFrame` header with "Accept" pinned in the header actions. | T-0609 |
| PG-27 | lobby room, milty lobby | all | Seat list: names, "Open seat", "Random faction", "No faction yet", "Players around the table" in Ambroise Firmin; seat rows cramped at 1366 ("(empty -> automat" cut). | Fonts per spec; seat row on two lines (name + badges / faction), name field full width. | T-0609 |
| PG-28 | lobby room | all | Faction tiles: names in Ambroise Firmin; filter capsules; "CHOOSING FOR: SEAT 4" capsule in a third style. | Display-font names; filter chips per spec; choosing-for as a section heading with the seat colour dot. | T-0609 |
| PG-29 | lobby room, milty lobby | all | Map hex numbers in Ambroise Firmin ("1 P1"); disabled START GAME in an outlined serif style unlike every primary. | Display font; primary button spec (disabled = 0.45 + reason line, already there). | T-0609 |
| PG-30 | milty lobby | 1366 | Draft status panel ("Milty draft - waiting to start") takes ~150 px above the three columns; seat chips "EMPTY" are dashed capsules in a fourth chip style. | Compact one-row status strip; seat chips per filter-chip spec with a status dot. | T-0609 |
| PG-31 | faction preview (lobby modal) | all | "CHOOSE FOR SEAT 1" is an orange glowing capsule in Ambroise Firmin, unlike every other primary; heading as PG-10. | Primary button spec; heading per PG-10 (shared component, fixed once in T-0607). | T-0609 |
| PG-32 | menu-pax shot | 1366 | The PAX tile is below the fold, so the 1366 shot cannot show the switched-on state. | Audit nit, no UI change: `shell.audit.ts` scrolls the tile into view before the `menu-pax` shot. | T-0608 (shot step) |

Every gallery screen has at least one row above (menu, menu-pax, settings, how-to-play, load-game, rules, library, round, news, codex, codex-sol, lobby-browser, lobby-creator, creator-milty, slice-settings, milty-preview, lobby-room, faction-picker, milty-lobby, milty-lobby-draft).

## Earlier items (SHELL_REVIEW 2026-12-14, T-0604)

| Item | State on 2026-12-15 shots | Maps to |
|---|---|---|
| SH-01 right-only column, empty middle | Still present; the middle is the artwork by design (T-0601). Accepted. | - |
| SH-02 attribution cut / nested scrollers at 1366 | Fixed (attribution visible at 1280/1366). | - |
| SH-03 different furniture per width | Fixed (no stats, voice button at every width). Arrows return via T-0611 at every width. | PG-15 |
| SH-04 profile chip corner vs comment | Still present. | PG-13 |
| SH-05 caption contrast | Still present. | PG-12 |
| SH-06 voice button detached | Fixed (under the quote). | - |
| SH-07 dead centre | Accepted (artwork centre, user layout T-0601). | - |
| SH-08 uneven right gap | Fixed at 1366 (nav and logo share one right edge). | - |
| SH-09 lobby tabs on art | Still present. | PG-20 |
| SH-10 search 750 px at 1920 | Not re-measured; verify in the T-0609 shots. | PG-20 |
| SH-11 lobby dead areas | Still present. | PG-21 |
| SH-12 sidebar width jump | Not re-measured; verify in the T-0609 shots. | PG-21 |
| SH-23 codex header empty middle | Still present (all public pages). | PG-11 |
| SH-24 same 5 cards at 1920 | Not re-measured; `PageFrame` max width decides it. | PG-11 |
| SH-25 rows cut by the fold | Accepted (the page scrolls). | - |
| SH-26 random gold edge | Still present. | PG-09 |
| SH-30 small Try it | Fixed (larger); colour -> secondary spec. | PG-10 |
| T-0604 menu block narrower at 1101-1366 | Not reproduced at 1280/1366 (block ~270 px inside the portrait). Keep a 1180 px shot in T-0608. | PG-14 |

## Addendum: Milty preview and draft (user report 2026-12-15)

The user reported that the windows after the Milty creator - the draft preview of slices and factions, and the
Milty draft tabs - look ugly and unprofessional. Orchestrator (Opus) reviewed the shots; verdicts below.

| ID | Screen | Width | What is wrong | Fix | Owner |
|---|---|---|---|---|---|
| PG-33 | milty preview, milty lobby | all | Slice card = 440 px tall box where the hex cluster fills ~40 % of a black well; "HOME" plus a "_ _ _" placeholder under it reads as debug output. | Tighter card (map well sized to the cluster, no placeholder line; home hex shows the seat colour or an outline only). | T-0609 |
| PG-34 | milty preview, milty lobby | all | "Optimal R 9 · I 4 · F 1": mono letters inside outlined circles look like debug chips; the R/I/F meaning is not explained. | One compact stat row with the resource / influence icons used in game (planet card icons) and a tooltip "optimal value"; F (flex) labelled. | T-0609 |
| PG-35 | milty preview, milty lobby | all | Feature tags in five unrelated outline colours (wormhole violet, tech blue, anomaly orange, legendary gold) wrap to 2-3 rows and dominate the card. | Small icon chips (wormhole, tech skip colour dot, anomaly icon, legendary star) in one neutral chip style, one row, names in the tooltip. | T-0609 |
| PG-36 | milty preview, milty lobby | all | "Value 10.3" gold capsule on every card: raw decimals, no scale; "▸ Value breakdown" is a bare disclosure. | Value as a one-decimal number with a small bar vs the slice range (min..max of this draft); breakdown in a popover or tooltip. | T-0609 |
| PG-37 | milty preview | all | Full-width grey "Reroll" on every card is the heaviest element; Accept / Back are not visible without scrolling 7 slices. | Reroll = small icon button in the card header; Accept (primary) + Back pinned in the PageFrame header or a sticky footer. | T-0609 |
| PG-38 | milty preview | all | The factions offered by the draft are below the fold under the slices with no anchor; no overview of the whole draft (slices + factions) in one screen at 1920. | Two-pane layout at >= 1600 px (slices grid + faction column), or tabs Slices / Factions like the lobby; a count summary in the header. | T-0609 |
| PG-39 | milty lobby | all | "Take slice A" is a full-width grey button; "Taken by seat 1 (Auditor)" is a gold capsule on top; taken cards keep full contrast. | Primary "Take" only on your turn; taken slices dimmed with the seat colour edge and the seat name. | T-0609 |
| PG-40 | milty lobby Factions / Positions tabs | all | Not in the gallery: `e2e:shell` shoots only the Slices tab. | T-0609 adds `milty-lobby-factions` and `milty-lobby-positions` shots and applies the same card / chip spec there. | T-0609 |

## Count per owner

T-0607: 9 own (PG-03..PG-11) + the shared token / typeface work for PG-01, PG-02. T-0608: 9 (PG-12..PG-19, PG-32). T-0609: 20 (PG-20..PG-31, PG-33..PG-40). PG-01 and PG-02 apply in all three.
