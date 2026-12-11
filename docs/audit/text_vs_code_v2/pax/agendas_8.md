# pax/agendas_8 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:covert | match | "When this agenda is revealed, the speaker draws the next card in the agenda deck but does not reveal it to the other players. The speaker reads the eligible outcomes aloud (for, against, elect player, etc); the other players vote for these outcomes as if they were outcomes of this agenda, without knowing their effects. If it is Emergency Session, it is played as normal and the speaker draws the next card." | `src/core/agenda_phase.py:1402` | On reveal the speaker draws a hidden agenda (`:1402-1403`) and voting opens on that hidden card's outcomes (`:1414`, `_open_card` at `:1417`); the hidden draw loops over Emergency Session copies, placing each as normal and drawing the next still hidden (`:1366-1372`). |
