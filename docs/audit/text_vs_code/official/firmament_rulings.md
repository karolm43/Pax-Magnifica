# official/firmament_rulings - text vs code (T-0285, batch 2)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| F_firmament.md - x Nocturne | unclear | (empty section) | - | Empty ruling section; Nocturne is an Obsidian unit and has no component in this packet, so there is nothing to compare. |
| F_firmament.md - x The Blade's Orchestra | unclear | (empty section) | - | Empty ruling section; no matching component in this packet. |
| F_firmament.md - x Marionettes | unclear | (empty section) | - | Empty ruling section; no matching component in this packet. |
| F_firmament.md - x Malevolency | match | "it is mandatory during the status phase; this is an exception to all other promissory notes" | src/core/hooks/factions/firmament.py:1606 | Ruling has no component heading of its own (the note is not in this packet). Confirmed outside packet: PHASE/END where phase == status, condition only "in hand and not the Obsidian player" - not optional (1599-1620), so it resolves from the hand. |
| F_firmament.md - x Heaven's Hollow | unclear | (empty section) | - | Empty ruling section; the Hollow flagship belongs to the Obsidian side, no component in this packet. |
| F_firmament.md - x Vos Hollow | unclear | (empty section) | - | Empty ruling section; no matching component in this packet. |
| F_firmament.md - x Aroz Hollow | unclear | (empty section) | - | Empty ruling section; no matching component in this packet. |
| F_firmament.md - x Sharsiss Hollow | unclear | (empty section) | - | Empty ruling section; no matching component in this packet. |
| F_firmament.md - x Viper Hollow | unclear | (empty section) | - | Empty ruling section; no matching component in this packet. |
| F_firmament.md - x The Reaping | match | "Any trade goods that were on The Sowing are transferred to The Reaping when it flips" / "the trade goods from The Reaping are gained as two separate gains" | src/core/hooks/factions/firmament.py:1365 | Ruling has no component heading of its own. Confirmed outside packet: `reaping_harvest` takes the card's trade goods and does two separate `gain_trade_goods` calls (1373-1375); the flip keeps the breakthrough state and its trade goods (src/core/faction_flip.py:19-20). |
