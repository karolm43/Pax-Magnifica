# tionline.app - visual reference for T-0474, T-0476 (and what NOT to take for T-0472)

Observed 2026-12-13 in the in-app browser (DOM, computed styles, a11y tree; no screenshots). This is
**inspiration for structure, rhythm and motion only**. Never copy their art, logo, fonts or colours. Every
"Ours" note below is what we build.

## Lead with our strengths (user decision 2026-12-13)

Not a 1:1 port. Take from tionline.app only what works: one-screen room, clear seat rows, segmented
settings, rich list rows, shareable reference pages. Then make it **ours**, led by our two strengths:

1. **Our character art.** Full faction portraits (`frontend/public/faction_portraits/`), leader art
   (`frontend/public/leaders/`), `FactionPortraitLayer` / `portraitCandidates`
   (`frontend/src/domains/setup/FactionBackdrop.tsx`), quotes and lore (`FACTION_LORE`,
   `frontend/src/entities/lore/factionLore.ts`). Their faction art is small thumbnails in hexes and cards.
   Ours should be big and atmospheric: portraits as large plates and stage backgrounds, the quote set in our
   display font, lore one click away. Our portraits go big: tall plates, stage backgrounds, cinematic drift.
2. **Our UI.** Our existing look wins every tie: DS components (`frontend/src/ds/`), Ambroise Firmin /
   Handel Gothic, the orange→gold accent, our player panel, `CircularFactionIcon`, unit sprites in the colour
   picker, `GameIntro`-style portrait staging. Reuse these and extend them. Do not restyle them toward
   tionline.

Rule of thumb: copy their **information layout** (what is shown where, what is one click away). Do not copy
their **visual language**.

## Seeing the site live

The designer may open https://tionline.app/ in the browser tools to look at the home page and the lobby list
(read-only). Do **not** create lobbies, join games or log in: it is the user's account. The lobby room
section below was recorded from a lobby the director opened and closed on 2026-12-13.

## Global feel

| Aspect | tionline.app | Ours |
|---|---|---|
| Page background | near-black navy `#04060d` + a CSS starfield (many 1-1.5 px `radial-gradient` dots) that drifts slowly (`hm-drift`, 120 s linear, background-position shift) | DS page `--ds-page #0b0b0c`; a subtle starfield drift is OK (CSS only, off under `prefers-reduced-motion`) |
| Body font | "Chakra Petch" (techno sans) | DS body font (`frontend/src/ds/tokens.css`) |
| Display font | Orbitron 44 px uppercase, gold `#f5c451` for the key line | "Ambroise Firmin" for titles, "Handel Gothic" for labels/nav |
| Accent | brand blue `#12acfc` + gold `#f5c451` for CTAs | orange→gold `#f24a21 → #fca22b → #ffd34a` |
| Labels | small uppercase with wide tracking (~0.06 em) on tabs, buttons, tags | same rhythm, Handel Gothic |
| Panels | `rgba(12,18,34,.92)`, 1 px line `#22304f`, radius 10-16 px, inset top highlight `inset 0 1px 0 rgba(255,255,255,.04)` | DS `--ds-ground` surfaces, DS line colour, same radii |
| Primary button | solid gold fill, dark text, radius 10 px, 48 px tall, uppercase, lift on hover (transform 0.18 s `cubic-bezier(.2,.8,.2,1)`) | our orange→gold gradient button, same size and easing |

## Home - NOT a reference (user decision 2026-12-13)

Their hero (the Mecatol Rex centrepiece with a ring of faction hexes) is their signature. **Do not reproduce
it, or any variation of it.** Our home is our own idea: the "Transmission" broadcast (T-0472) and the "Your
saga" chronicle card (T-0479). The only things worth keeping from their home are generic: a clear primary
CTA above the fold, real stats in small type, and big picture tiles leading to the reference pages.

## Lobby list (T-0475 logic, T-0476 visuals)

- The header has a create strip ("Start a new game" + PUBLIC/PRIVATE segmented control + CREATE LOBBY).
  Below it, one row holds the tabs, the search field, a FILTERS button and REFRESH.
- **Segmented control:** 36 px pill group, dark fill, 1 px line, radius 10 px; the active segment is filled.
- **Tabs:** 40 px tall, radius 8 px, uppercase 13 px with tracking, each with a count badge
  ("OPEN LOBBIES 107").
- **Row:** a card, full width, ~93 px tall, `#111a30`, 1 px line, radius 12 px, inset top highlight. Hover
  changes border and background in 0.12 s. Columns left → right:
  1. Name (bold) over the host (muted).
  2. Seats: overlapping 26 px circles. Taken = filled with an icon; bot = chip icon; free = hollow. A 2 px
     ring in the row colour separates them, and the z-index decreases left→right. Next to them: "**4/6**
     seated · 2 free".
  3. Who: host + "5 computers" with a chip icon.
  4. Running-game status: "Round 2 · Action", "Waiting on X for 5 min".
  5. Map name ("Official map", "Random balanced", "Built by the players").
  6. Tags: 10 px uppercase pills, `rgba(255,255,255,.05)` fill, radius 4 px.
  7. "10 VP".
  8. Visibility.
  9. "moved 5 min ago · created 7 min ago".
  10. One action button (JOIN / WATCH).
- "Show 20 more of N" pager at the bottom.

## Lobby room (T-0474)

- **Top strip:**
  - "‹ LOBBIES" back link.
  - Inline-editable lobby name (text field styled as a title).
  - Host, Live, "1/6 seated".
  - PUBLIC/PRIVATE segmented control.
  - COPY INVITE LINK, INVITE FRIENDS, LEAVE. Leave closes on a second click: the button becomes "Click again
    to close", with no modal.
- **Settings column:** grouped under small uppercase headings (EXPANSIONS, SETTINGS, BOARD). Every option is
  a label above a segmented control (players 2…8, 10/12/14 POINTS, OFF/ON, EVERYONE/HOST ONLY/OFF,
  OFF/BLITZ/STANDARD/RELAXED/CUSTOM). The speaker is a select.
  - A time preset reveals a 2-column read-only grid of its numbers. Custom makes them editable.
  - "RANDOM POOL" is a wide button "ALL N FACTIONS · CHOOSE". It opens a modal of toggle chips with Close.
  - Board: a segmented map choice. Below it a map card with name, tag and player count, a small map preview
    with numbered seats, and VIEW LARGE.
- **Table column:** heading "PLAYERS", a list "Seats around the table". Each row has:
  - position chip ("Random position, drawn when the game starts. Change")
  - player name
  - Host icon
  - faction button ("Random faction")
  - colour swatch button
  - READY state
  - Open seats read "Open seat" with an ADD COMPUTER button.

  Under the list sit a big START THE GAME button (disabled while blocked) and a `status` line naming the
  blockers ("Seats 2, 3, 4, 5 and 6 need a player or the computer.").
- **Chat column:** heading CHAT, one feed where system lines ("X changed the galaxy to …") and player
  messages each carry a time, plus a textbox and SEND (disabled when empty).
- **Faction picker modal:** ~920 px wide over a scrim, title "CHOOSE A FACTION", "Random" first, then one
  row-card per faction:
  - Left: art block = the portrait with the faction symbol overlaid in a corner. Player colour comes in via
    `--pc`.
  - Right: bold name, a muted one-line list of ability names · commodities · faction tech · promissory note,
    then "COMPLEXITY" with 3 pips.
- Ours keeps **our** rich right-hand preview (portrait stage, quote + author, lore, full `FactionSummary`),
  which they do not have. Their card grid is our left half. Draw two shows only the 2 offers, as large cards.
- The colour and position pickers are popovers anchored to the row (`aria-expanded` on the button), not
  modals.

## Motion summary

| Name | What | Timing |
|---|---|---|
| starfield drift | background-position shift | 120 s linear infinite |
| button lift | transform | 0.18 s `cubic-bezier(.2,.8,.2,1)` |
| row hover | border-color, background | 0.12 s |
| toast / modal in | fade + rise 4-8 px | ~0.2 s |

All motion is off under `prefers-reduced-motion`.
