| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:crf6 | match | "ACTION: Purge 3 of your cultural relic fragments to gain 1 relic." | src/core/relic_forge.py:28 | The ACTION regex at line 28 parses 3/cultural/1 from the card text; forge() purges the chosen set (line 173) and draws rule.relics (line 174), so an empty relic deck still purges per the ruling. |
