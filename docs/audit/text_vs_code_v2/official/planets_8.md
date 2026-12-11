| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| planets:mrte | match | "You may exhaust this card and discard 1 secret objective at the end of your turn to draw 1 secret objective" | src/core/hooks/planets_legendary.py:631 | Discard validated as unscored in-hand secret at :634-636; discard then draw at :639-640 "secret_objectives.discard_unscored(state, pid, objective_id)" / "secret_objectives.draw(state, pid, None)" |
