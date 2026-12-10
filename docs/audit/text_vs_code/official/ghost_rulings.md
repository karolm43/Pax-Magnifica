# official/ghost_rulings - text vs code (T-0285, batch 2)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| F_creuss.md - Wormhole Generator Ω | match | "cannot place wormhole tokens in the home system of an eliminated player, unless the Creuss player controls a planet in that system" / "may be placed in The Fracture" / "Neutral ships prevent ... placement" / "in an entropic scar; the card is exhausted and the token is then discarded" | src/core/hooks/factions/ghost.py:213 | Ruling section has no component heading of its own (it is the Ω version of `technologies:wg`). Packet has no code; confirmed outside packet: `token_systems` (213-226) allows a home system only when the resolver owns a planet there, excludes systems with another player's ships (`_foreign_ships`) and keeps The Fracture; `place_or_move_token` (229-251) removes the token in an entropic scar after `pay_cost` exhausted the card. |
