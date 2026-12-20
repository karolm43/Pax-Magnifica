# Custodian Engine

A local Twilight Imperium 4 engine: the backend referees the rules, the viewer renders one game document, and bots play through the same rules.

## Activity feed

**Activity entry**:
One line of the turn log, derived from the difference between the game state before and after one committed step. It carries an **Activity action** and zero or more **Activity facts**.
_Avoid_: log line, event, history item

**Activity action**:
The headline kind of an **Activity entry** (what the player did), drawn from a closed vocabulary.
_Avoid_: label, event type

**Activity fact**:
One visible effect inside an **Activity entry** (a unit destroyed, trade goods gained, a card drawn), drawn from a closed vocabulary of fact types.
_Avoid_: detail, sub-event, effect line
