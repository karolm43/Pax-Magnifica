# In-game UI refactor

Status: **ACCEPTED by the user on 2026-12-22.** Local before / after shots and references: `fuzz_reports/ui-refactor/`
(git-ignored; the TI Digital images there must never be committed, the repository is public).

## User decisions (2026-12-22)

1. Strategy pick goes full focus (blurred, dimmed table, cards centred) with a way to look at the map. Other blocking
   decisions follow the same pattern.
2. The action screen changes strongly: players as small portraits with VP and strategy cards instead of the WAITING list,
   one top bar instead of two. The map and the player panels on it stay.
3. Opus designs, screen by screen, in a separate worktree. The user judges in the running game first; tests and reviews
   come after. Strategy pick first, battle last.
4. Resource bar like the TI Digital one (`fuzz_reports/ui-refactor/ref-user-topbar.png`): economy left, three
   command-token triangles in the middle, technology colours right. We take the structure, not the artwork.
5. Cards must look like cards and be smaller, above all in the transaction. The transaction is rebuilt completely.
6. The user's faction art (`frontend/public/faction_portraits/`, 66 factions) is to be used.
7. Hand dock may be redesigned like `fuzz_reports/ui-refactor/ref-user-hand.png`: named sections visible together
   (strategy, action cards, secrets, promissory notes) with overlapping cards, instead of one tab at a time.
8. The activation / turn action bar and all function buttons may be redesigned the same way (hexagonal icon buttons in
   the reference), and the activity feed too. Everything should look modern.
9. The action bar must not shrink or grow between turns.
10. Battle, invasion and similar scenes: the user likes their graphics and the arrangement of their boxes. Keep both.
    Only the UI layer changes: frames, buttons, headers, type and the hand, which is visible there too and must be the
    same hand as on the action screen.
11. The agenda phase, the game setup and the faction pick are to be redesigned too. Of the full-screen views only the
    main menu is liked as it is: it stays untouched and is the first style reference.
12. Time does not matter, professional quality does. TI Digital on Steam may be a model for style too, not only structure
    (still none of its files). Designers get artistic freedom: tickets state problems and outcomes, and the style is
    chosen by the user from three real directions (T-0869) before any screen is rebuilt.

### Answer to the three styles (T-0869 round 1, user 2026-12-22)

Overall: all three went too far from the look the app already has. Base = **style A**, closer to the current app, plus parts
of B and C. Where these lines differ from decisions 1-12 or the Direction section, these win.

13. No artwork behind the map: it makes the screen unreadable. A calm, plain background.
14. **The panel under the board (hand dock) stays exactly as it is now on `main`.** The user calls it good UI; it is not
    redesigned. Replaces decision 7 and Direction 6.
15. Far fewer faction graphics. Never on cards: small cards show the card backs we use now, as in the hand dock.
16. Top bar: B's general idea, but B's version looks unprofessional. It may be asymmetric and in rows, like TI Digital. The
    round number is not important. Where TI Digital shows technology colours, we show the player's **ships** instead
    (replaces that part of decision 4). Working reading until the user sees it: one icon per ship type with the number
    on the board, and how many are left to build on hover.
17. Actions: B's radial hexagon menu, with Pass / End turn in its centre. C's seal-like button is liked, as End turn.
    The activation panel has to be rethought.
18. Strategy pick: the user wants to see the real strategy cards with their artwork. The picked card stays visible as a
    card during the game.
    When it is used, it **flips to its back**. Backs exist: `assets/emojis/cards/SC1Back.png` to `SC8Back.png` (128x128).
    Addition to 14 (user, later the same day): the dock's **bar** does change. Undo / Hold / Boosts follow TI Digital's
    look, and the sections carry written names (action cards, secret objectives, promissory notes...). The **cards** in
    the dock stay as they are.
    Addition to 16: tactic / fleet / strategy use the player's faction command token art, which the game already has.
    All full views stay reachable from the action screen: Objectives, General, Player, Players, full log.
19. Transaction: not understandable in any style - too little information, too much faction art. Cards in it are small
    cards that look like cards.

After round 2 (2026-12-22) the user played with style D. It stays the base, with these corrections:

20. Everything the old top panel offered stays reachable: the map lenses, board search, guide, keyboard shortcuts, settings.
21. The page buttons (Objectives, General, Player, Players, Full log) are ugly as plain text and get a real design.
22. The menu button opens a proper menu (settings and the like), never the old header row.
23. The whole area under the board (score, objectives, laws, player areas) stays, reached by scrolling as on `main`.
24. The strategy card on the table is smaller, has no added frame and does not jump on hover. A played card stays on its
    back, also on hover.
25. The top bar also counts infantry, mechs and structures (space docks, PDS), not only ships.
26. The brand reads "Custodian Engine".
27. The Activity list scrolls in place. The user was unsure; this is the orchestrator's choice until they see it.
28. End turn does not rotate on hover, and its display font goes.
29. Less text everywhere. No line that repeats what the picture already shows, such as "Played this round" or
    "Choose a system".

30. Top bar symmetry: resources and units mirror each other around the command tokens in the centre, at equal distance.
31. The transaction panel of style D is rejected and rebuilt from scratch. The user expects the remaining old windows
    (full views, decision windows, combat) to need a rebuild too; they follow screen by screen (steps 4-7).

32. Strategy pick: style D's full-screen grid of eight cards is dropped. The fan of cards from `main`
    (`StrategyCardTable`) comes back; it may be rebuilt, but it stays a fan and the rest of the game UI stays visible and
    usable around it. It must not cover the player list, as it did on `main`. Real card art, as in 18.

33. One vertical axis: the centre line of the Fleet token in the top bar runs through the centre of the board (small, but
    the user calls it important).

34. **The art style of D is accepted** (user, 2026-12-22: "styl arystyczny bardzo mi się podoba"). The transaction panel is
    still wrong and leaves the prototype: the user plans it with the director. No new ticket starts until then.

35. Softens 24: the strategy card on the table, used or not, may lift gently on hover and may have a delicate frame, close to
    what it had, only subtler. A used card still shows its back, but a click opens its text, the same as for an unused card.

36. Clarifies 35: the click on a strategy card, used or not, opens the same info bar that an action card in the hand has, with
    the card's description. It does not turn the card over or show its printed face.

37. **Style D is accepted as a whole after round 3** (user, 2026-12-22), prototype commit `a315f72d` on `prototype/art-direction`.
    It is the visual reference for the production tickets; the code itself is throwaway. Known gaps for those tickets: the
    fan has no recipient choice for the law Checks and Balances and was not tried with two cards per player; the area under
    the board, the full views, decision windows and combat still have the old look; the transaction is a local demo.

Planning with the director (user, 2026-12-22, evening). Where these differ from earlier lines, these win:

38. The players list and the activity feed get a delicate background: dark, slightly see-through, in the hand dock's colour,
    without a strong frame.
39. Strategy pick: the fan stands higher, with a clear gap above the dock, under one heading that names the phase and the task
    ("Strategy phase - choose your card", or who is choosing). Only the board is gently dimmed (narrows decision 1); the rest
    of the UI stays normal.
40. The panel under the board stays as it is in the prototype.
41. A list of every player passing a pause becomes "Everyone passed"; the names stay reachable by unfolding.
42. Windows that are not rebuilt yet take the new colours and frames together with the game screen.
43. Order: game screen (T-0867, which absorbs T-0868), then the transaction (T-0866), then a pause in UI work: the user plays
    and names what is in the way. The online beta runs beside it. The other windows come later.
44. Transaction reference: the Trades screen of tionline.app (`docs/plans/trades-rework.md`), but as one window over the dimmed
    board, not a full screen.
45. The partner is chosen from large player cards with our faction portraits, in style D (narrows 15 and 19: portraits belong to
    this choice, not to the cards or the give / get table).
46. Debt stays and is a main part of the table: promising what you do not have, or dealing with a non-neighbour. One Debt section in
    both columns takes over the two controls that do the same today. The Trade card deal and the wash are a main case too.

After playing the built screen (user, 2026-12-23, T-0867 round 2). Where these differ from earlier lines, these win:

47. A click on the own strategy card shows its text and a Play button on it, in the style of the screen (extends 36).
48. The strategy pick heading is too poor as text in a box; it gets a real design that belongs to the screen, like the buttons.
49. Activity: full strength at the top, fading the further down the history goes; the full log stays behind the expand button.
50. The chat button stays in the lower left corner; neither it nor the open chat covers the strategy card.
51. Scrolling from the board to the player areas stays as it is, but the UI hides, returns and shrinks smoothly and gently.
52. End turn pulses gently when ending the turn is what is left to do.
53. A click on a system changes nothing in the right column. It offers two things at the system: Activate and More info. The
    tactical panel appears only after the activation.
54. The tactical panel then stands where Activity is, because there is no room between Activity and the wheel at a large UI
    scale. No clutter: Activity folds away for that time and can be unfolded.
55. The player list and Activity can each be folded and unfolded by the player.
56. `?` helps also at Undo, Hold and Boosts, and elsewhere where a button is not obvious.
57. Reaction and decision windows are good in themselves but not consistent ("Optional" is there only sometimes). The designer
    reviews all of them and makes them one family.
58. The highlight of the active system gets a new look and belongs to the map: it moves with its hexagon, never behind it.
59. The strategy pick stands higher on the screen and looks better as a whole (extends 48). The designer shows two variants in the
    running game and the user picks one.
60. No function of the old screen gets lost, for example dragging a command token onto a system. The agreed list of what comes back
    and what does not is in T-0867.
61. The map moves equally far to the left and to the right.
62. Piles of many command tokens on the player fields stay inside their hexagon and are readable.
63. The victory points in the player list get a fine look of their own, and the leader a different one than the rest.
64. Reaction windows can be moved by the player and remember their place, because they appear and disappear. The other panels keep
    fixed places and fold (55).
65. The strategy cards form a fan, as before. On hover and when picking they only animate gently; no card grows large or to the
    whole screen. This holds for both variants of 59 (user, 2026-12-23, after seeing the round 2 work in progress).
66. Strategy pick: variant `b` (settles 59), but without its new text panel. A click on a card opens the info window the game
    already shows for a strategy card (`StrategyCardDetailsCard`), with a "Confirm choice" button in it, placed closer to the
    middle of the screen. This replaces both the text panel and the separate Take button (user, 2026-12-23).
67. The fade at the bottom of Activity takes the panel's background with it, not only the text (extends 49; user, 2026-12-23).
68. Folding is sideways: the player list slides out to the left, Activity to the right (extends 55; user, 2026-12-23).
69. A large UI scale is not supported in a small window (user, 2026-12-23). The slider ends at the highest 5% step at which the
    layout viewport stays at least 1280x720 (never below 100%): 125% at 1366x768, 115% at 1280x720, 150% from 1920x1080 up. The
    stored choice is kept and comes back in a bigger window; the phone layout keeps its range. Built in T-0867.
70. The activation bubble (left click on a system) is far too large and becomes clearly smaller (user, 2026-12-23). Built in T-0867.
71. The hand dock may get a gold accent (user, 2026-12-23, "maybe"; softens 14). It is a proposal the user judges in the running
    game; layout and size of the dock stay. Built in T-0867.
    Both 70 and 71 accepted by the user in the running game (2026-12-23); the new screen may go to `main`.

After playing the merged screen (user with the director, 2026-12-23, evening). Where these differ from earlier lines, these win:

72. After "Activate system" a short line tells the player to click a system on the board. The whole map is not highlighted (T-0875).
73. In an invasion without a defender the planets glow, and its small window stays but is rebuilt (T-0875, T-0877).
74. A used legendary planet ability is grey and says so wherever it is shown (T-0875).
75. A plain click on a planet card in a player area shows information; only Shift + click moves the map to the planet (T-0875).
76. In a pile of command tokens the upper token covers the lower one, so only a strip of the lower emblem shows (T-0875).
77. No icons or emoji in text, in the whole game. They may stay on buttons. Director's reading, told to the user: game symbols beside
    a number (resources, influence, trade goods) stay (T-0876).
78. The hand is the same everywhere, battle included: normal size, never widened. It may cover the bottom of the battle, whose board
    runs down to the lower edge of the screen, with only the usual top bar above. Changes 10 and `UI_DECISIONS.md` (h) (T-0877).
79. Production leaves the action column and is a large screen again, not necessarily full screen: the UI stays visible as in battle (T-0877).
80. The command tokens in the top bar are sometimes too large and uneven: one size, one rhythm (T-0877).
81. A window that needs the map for its choice is a small panel at the side; one that does not is a large scene (director's proposal).
82. Construction stays as it is, like every other strategy card window: no artwork, no rebuild.
83. Technology works well but looks outdated: new look, same functions. The user may deliver a backdrop (T-0878).
84. The agenda is probably fine as it is: no redesign for now (replaces 11 for the agenda and step 5b).
85. The transaction stays a ticket of its own (T-0866). Order: fixes (T-0875, T-0876), scenes and production (T-0877), transaction
    (T-0866), technology (T-0878), then game setup with the lobby look.
86. Units dropped on the active system go straight into the flight plan; drops from several systems, then one Fly (T-0879, runs first).
87. "No movement - next step" says what it does ("End action without moving") and is not gold while ships can reach the system (T-0879).
88. The chat button has the corner, the own strategy card stands beside it, the chat opens above them (T-0875).
89. Reactions has a silver rim, gold only while a pass is declared in advance (T-0875).
90. Objectives and General become one page (T-0880). Player and Players are reviewed in the same ticket.
91. The end-of-turn effects keep opening by themselves after the last action (T-0863 stays). They are headed "End of your turn", and
    while something can still be used no button reads "End turn" (T-0881).
92. Back from the old screen: the best use of the planets in the top bar, whose move it is with the player list folded, the full log on every
    page (T-0875), and a line about skipped steps (T-0881). The sound settings stay in the menu.
93. The end of an action is announced: the ships land, then the game says that the action is over and what was skipped (T-0881).
94. The user delivers the technology backdrop (T-0878). Game setup, the game lobby, the login and the online table
    list are one ticket, T-0882 (T-0838 merged 2026-12-23). They use the main menu picture; the room gets `lobby.jpeg`
    (delivered 2026-12-23, replaces `strategy2.jpg`). The technology backdrop is `tech1.jpeg`.
95. "Best" on the top bar (T-0875) was not understood. The best use of the planets becomes the main number, the maximum stands beside it,
    smaller but readable; the user picks from two variants (T-0877; T-0883 merged 2026-12-23). Changes 92 for this one point.
96. **No phone version** (user, 2026-12-23): the game is not meant for phones now, so nothing is planned, designed, built, tested or reviewed for
    them. The phone code that exists stays as it is, unattended. It may come back later, only when the user asks.

## Problem

The user finds the game UI unprofessional, and design tickets take long without a visible change.

- Work was split into element-sized tickets. T-0860 needed two attempts for a few pixels of emblem alignment, while its
  own screenshot showed the strategy fan lying unreadable on top of the player panels.
- The user saw results only after tests and two reviews.
- T-0859 ran on Opus, so the model alone does not explain it.
- There is no single surface system. Count by code survey, 2026-12-22:

| Thing | Parallel implementations |
|---|---|
| Panel / window surface | at least 8 shared (ds `Paper`/`Card`, ds `Modal`, `FullscreenWindow`, `AppModal`, `DecisionFrame`, `Surface`, `Panel`, `hudChrome .plate`), plus per-feature CSS |
| Panel header | at least 6 |
| Chip / pill | at least 5 |
| Tab strip | at least 4 |
| Section heading, list row | at least 6 each |
| CSS files / distinct hex colours in them | 345 / 386 |

## Research

### Twilight Imperium Digital (official, Red Square Games)

Source: the five screenshots on the Steam store page, https://store.steampowered.com/app/3669430 (viewed 2026-12-22).
Promotional shots of an unreleased game: evidence of its visual language, not of how it plays.
The images are not ours: keep them out of this public repository.

| Observed | Our game today | Take |
|---|---|---|
| A played card or an open window blurs and dims everything else | The strategy fan has a scrim only under the arc | One focus backdrop for every blocking decision |
| One cream-gold plate per view for the main step | Gold, blue, green and red accents compete | Gold = your next step, player colour = identity |
| Current phase and End turn sit together in one corner | Phase and active player repeat in the top bar, phase panel, turn panel and hint | Each fact has one home |
| Players are compact seats: portrait, VP, strategy cards | Text rows with a WAITING label on every row | Seats; mark only the active or passed player |
| Hairlines and cut corners, few filled boxes | Boxes inside boxes; almost every log entry is outlined | Space and one rule instead of boxes |
| Hand is always visible as named cards | Restored whole-card dock | Keep ours, the user prefers it |

Never copied: their artwork, icons and font files. Palette and mood are open until the user picks a direction in T-0869.

### Sound

- Only one pack (Kenney UI Audio) was ever auditioned; four other sources gave no files (T-0851).
- Sonniss GDC bundles: royalty free, commercial use, no attribution. Licence 2.0 (effective 2026-08-27),
  https://sonniss.com/gdc-bundle-license/, forbids supplying the sounds "as sound effects" to others, also modified, and
  forbids AI training use.
- **Our GitHub repository is public and `assets/extra/` is tracked.** Files from Sonniss must therefore stay git-ignored
  and ship only inside the game build. Whether a build with loose `.ogg` files is fine under the licence is unclear:
  ask Sonniss before the public beta.
- Whether the 2026 bundle has enough sci-fi interface sounds is not checked yet (track list is linked on
  https://gdc.sonniss.com).

## Direction

1. **Three surfaces only.** `hud` (docked, quiet), `focus` (blocking decision: blurred, dimmed table, content centred on
   the viewport), `scene` (battle, invasion, council, trades).
2. **One home per fact.** Active player: turn order. Phase: phase panel. Your possible actions: turn panel.
3. **The action bar never changes size or place.** Outside your turn the same compact icon buttons stay where they are,
   muted, and the bar says who is playing. On your turn they light up. (The shrinking panel of the 2026-12-22 mock was
   rejected by the user as ugly.)
4. **Gold means "your next step".** At most one gold plate per view.
5. **The board is zoomable and stays the hero.** A focus decision needs a "look at the map" toggle; the fan's existing
   collapse button does this.
6. **Hand dock:** the `c588879c` whole-card tile is restored as the interim look (2026-12-22). Final look: sections side by
   side with overlapping cards; a card rises to its whole face on hover or focus (step 3).

## Architecture

One deep module in `frontend/src/ds/` owns surface, header, footer, backdrop, layer, escape and hand clearance. Callers
pass a kind, a title and actions; they do not style frames. `AppModal`, `DecisionFrame`, `Surface`, `Panel` and
`hudChrome .plate` move onto it and are then deleted. Logic, requests and window slots do not change.

## Order

Each step is one whole screen and one ticket.

| Step | Screen | Ticket |
|---|---|---|
| 0 | Art direction: three styles in the running game, the user picks | T-0869 |
| 1 | Game screen in style D with the strategy fan; shared windows take its colours | T-0867 |
| 2 | Trades and transaction (logic first: T-0864) | T-0866 |
| - | Pause: the user plays the new screen (decision 43) | - |
| 4 | Tactical action, production, Decisions | written after the pause |
| 5a | Game setup and faction pick: full redesign in the main menu's style, with the faction portraits; login and online tables with it | T-0882 |
| 5b | Agenda phase (council): full redesign; status phase and exploration with it | later |
| 6 | Battle and invasion: UI layer only, graphics and box layout stay (battle CSS is 7972 lines with many pinned effects) | later |
| 7 | Delete the replaced surfaces | later |

Steps 4-7 get tickets once the accepted screens have settled the pattern. Sound is parked (user, 2026-12-23): the sets C1-C3
of T-0870 are rejected, the current sounds stay, and the subject comes back later with a new ticket (T-0854 closed).

One small card face (card art, name, one status line; full text on hover or focus) is shared by the hand dock and the
transaction.

## Working rules

- Worktree `..\pax-game-screen-proto`, branch `ui-refactor` created from `main`; the branch `prototype/game-screen` stays
  as it is. Builders keep working on `main`. Each accepted screen is merged before the next one starts.
- Per screen: designer builds it -> type check and shots at 2560x1440 -> orchestrator starts the game from the worktree
  and gives the user the address -> user's yes -> test updates, ticket QA, both reviews, commit, merge.
- The direction picked in T-0869 outranks older look rules in `STYLE.md` and `UI_DECISIONS.md`; the first screen ticket
  updates them. Behaviour rules, layers, font floor and accessibility stay.
- Sketches and mock-ups in tickets are input, not orders: the designer may solve the stated problem differently.
- A user "no" is a new design round, not a failed rework round. Two rounds without a clear visible difference: stop and
  go back to the director.
- CSS-string tests that pin old looks are replaced by behaviour tests. Token, layer, font-floor and window-slot guards
  stay.

## Out of scope

Game rules, backend, map tile art, main menu, PAX content.
