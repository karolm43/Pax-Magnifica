# official/explores_6 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:crf2 | match | "ACTION: Purge 3 of your cultural relic fragments to gain 1 relic." | src/core/relic_forge.py:52 | FragmentRule parses kind/needed/relics from the card text (27-28 regex, 52-54); forge purges the chosen set (173) and draws rule.relics relic(s) (174-178); validate enforces exactly needed of one kind (148-149). |
