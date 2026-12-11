# pax/agendas_4 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:artifact | match | "For: The speaker rolls 1 die. If the result is 7-10, each player may research 2 technologies. If the result is 1-6, destroy all units in Mecatol Rex's system, and each player with units in systems adjacent to Mecatol Rex's system destroys 3 of their own units in each of those systems. Against: Attach this card to the Mecatol Rex planet card. The player who controls Mecatol Rex gains 1 victory point, and loses 1 victory point if they lose control of Mecatol Rex." | `src/core/hooks/agendas_pax_1.py:861` | Roll threshold is read from the card text, PAX "result is 7-10" (`src/core/hooks/agendas_directives.py:236-251`), then the shared outcome (`:266-283`); research count 2 and losses 3 at `agendas_directives.py:88-89`. Against attach and +/- 1 VP on control change at `agendas_pax_1.py:893-942`. |
