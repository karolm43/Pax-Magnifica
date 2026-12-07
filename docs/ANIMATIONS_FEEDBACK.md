# Animation feedback (user's inbox)

The user writes here, in Polish, what they dislike in an animation and how it should change. The orchestrator
reads this file at the start of every animation session, turns each open entry into a ticket (or a line of an
existing ticket), and moves it to "Taken" with the ticket id. Nobody else edits the "Nowe" section.
Every ticket made from an entry quotes the user's Polish text verbatim in `## Context`, so the designer works from
the user's own words, not from a worker's paraphrase. The orchestrator checks each draft before a designer starts.

Format: one bullet per animation. Name the animation as the `/dev` menu shows it (unit, version I/II, scene),
then what is wrong and what you want instead. A screenshot path or a time ("w 3. sekundzie") helps but is optional.

Example:

- Exotrireme II, wejście: płomień za długi, zasłania inne statki — skrócić o połowę.

## Nowe (pisz tutaj)

-

## Taken (orchestrator)

| Entry | Ticket | Status |
|---|---|---|
| (2026-12-07, said in chat) "jak statki wlatują to jest taka chwila pauzy, rozjeżdżają się i dopiero pojawia się animacja; ogólnie pomysł spoko, ale bez tej przerwy, że wlatują w szyku, a potem ustawiają się w inny - wygląda to dziwnie, pewnie dotyczy to wszystkich" | T-0160 | open |
