| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:hrf1 | match | "ACTION: Purge 3 of your hazardous relic fragments to gain 1 relic." | src/core/relic_forge.py:28 | Same _ACTION regex handler: kind "hazardous", needed 3, relics 1 parsed from the card text; forge purges (line 173) and draws 1 relic (line 174), empty deck still purges per the ruling. |
