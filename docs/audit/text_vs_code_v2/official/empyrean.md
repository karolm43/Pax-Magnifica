| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| abilities:dark_whispers | match | "During setup, take the additional Empyrean faction promissory note; you have 2 faction promissory notes" | src/core/game_setup.py:81 | "hand.extend(n for n in faction.promissory_notes if n not in hand)"; Empyrean faction data lists 2 notes at assets/data/factions/pok.json:86 "\"promissoryNotes\": [\"dark_pact\", \"blood_pact\"]"; declared core rule at src/core/hooks/factions/empyrean.py:187 |
