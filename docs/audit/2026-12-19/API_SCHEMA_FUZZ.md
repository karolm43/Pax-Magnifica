# API schema fuzz — 2026-12-19 (T-0735)

Schemathesis 4.36.4 against the FastAPI app in-process (ASGI transport, no server process).

## Run

- Command: `uv run python scripts/api_schema_fuzz.py --minutes 20` (defaults: `--max-examples 20`).
- Seed: `645207649` (recorded in the report; reproduce the same run with
  `uv run python scripts/api_schema_fuzz.py --minutes 20 --max-examples 20 --seed 645207649`).
- Budget: 20 minutes; engine stopped by `max_time` after 1200.0 s.
- Game: 3-player official game (`arborec`, `ghost`, `hacan`), `X-Actor-Id: p1`, injectable fixed
  clock, in-memory event store, temporary `saves/`, `bug_reports/` and `lab/` folders.
- Scheme: stateless fuzzing phase only (`examples`, `coverage`, `stateful` disabled); the only
  check is `not_a_server_error` (2xx/3xx/4xx expected).
- Routes: 245 operations in the OpenAPI schema, 245 selected and seen (0 excluded; the guard
  excludes `DELETE /saves/*` and `/shutdown`/`/quit` if ever added, none exists today).
- Scenarios: 4424 success, 33 failure, 1101 skip; 0 engine errors (`NonFatalError`/`FatalError`).
- Report (local, git-ignored): `fuzz_reports/api_schema/2026-12-19T13-56-17/report.json`.

## Distinct 5xx (one row per route + exception type)

| Route | Method | Exception | Status | Occurrences | Reproducer payload |
|---|---|---|---|---|---|
| `/epilogue/open` | POST | `KeyError: 'player'` | 500 | 14 | no body |
| `/history/goto/{seq}` | POST | `OverflowError` (SQLite INTEGER) | 500 | 18 | `seq = 7599336330253913442766835129778176` |
| `/lobby/watch` | POST | `TypeError` (non-ASCII `hmac.compare_digest`) | 500 | 9 | `{"name": "p \udb61\udef85\uda03\udf0c\u00ef\u00f1\u00f0\ud95e\udcd8", "token": ":\u0003O\u00ba\u00edG\u00f8\ud876\udf0aO\u00c8\u0015\udab6\udfae\udbbc\udf389\ud973\ude81\u00e6\ud81e\ude8c\u00d9\u00df\u0091\u00f6\u00b8\u5cc7L\u0083\u00dcd"}` |
| `/player/hand/set` | POST | `KeyError: 'player'` | 500 | 72 | `{"player_id": "neutral"}` |
| `/player/tech/toggle-exhaust` | POST | `KeyError: 'player'` | 500 | 74 | `{"component_id": "promissory_notes", "player_id": "neutral"}` |
| `/player/{player_id}/edit` | POST | `KeyError: 'player'` | 500 | 38 | path `/player/neutral/edit`, body `{}` |
| `/transactions/state` | GET | `KeyError: 'p2'` | 500 | 15 | query `player=D%C3%A5%C3%B5%C3%88s%C3%98%C2%97j%C2%8F%06%F2%B1%B1%97%C3%AD%C2%87%C3%93` |

No other route produced a 5xx in this 20-minute run. Occurrences count every failing check node
reported by the engine (including shrunk/replayed attempt cases), not distinct requests.

## Details

### `POST /epilogue/open` — `KeyError: 'player'` (500)

Exception from `src/core/hooks/reactions_combat.py:1170` (`sustain_outside_combat`): an entry in
`state.sustain_trace` has no `"player"` key (`e["player"]`). State-dependent: the shared game state
had been mutated by earlier fuzz requests (`GameState.sustain_trace` is an untyped `list[dict[str,
Any]]`); on a fresh game the same empty-body request returns 422 ("The game has not ended yet.").
Report curl:

```bash
curl -X POST -H 'X-Actor-Id: p1' http://testserver/epilogue/open
```

### `POST /history/goto/{seq}` — `OverflowError: Python int too large to convert to SQLite INTEGER` (500)

Thrown by `src/core/event_store.py:324-325` in `EventStore.goto`
(`self._conn.execute("SELECT seq FROM snapshots WHERE seq = ?", (seq,))`) for the out-of-range
path parameter `7599336330253913442766835129778176`. Reproduces standalone on a fresh game:

```bash
curl -X POST -H 'X-Actor-Id: p1' http://testserver/history/goto/7599336330253913442766835129778176
```

### `POST /lobby/watch` — `TypeError: comparing strings with non-ASCII characters is not supported` (500)

`src/api/seats.py:434` runs `hmac.compare_digest(token, watcher.token)` over str tokens; a token
containing non-ASCII characters raises. Precondition: a lobby is open and at least one spectator
already exists (`POST /lobby/open`, then one successful `POST /lobby/watch`, then a watch request
with the non-ASCII token). Payload from the report (tokens are JSON-escaped):

```json
{"name": "p \udb61\udef85\uda03\udf0c\u00ef\u00f1\u00f0\ud95e\udcd8", "token": ":\u0003O\u00ba\u00edG\u00f8\ud876\udf0aO\u00c8\u0015\udab6\udfae\udbbc\udf389\ud973\ude81\u00e6\ud81e\ude8c\u00d9\u00df\u0091\u00f6\u00b8\u5cc7L\u0083\u00dcd"}
```

### `POST /player/hand/set` — `KeyError: 'player'` (500)

Same `sustain_outside_combat` provider (`src/core/hooks/reactions_combat.py:1170`) after state was
mutated by earlier fuzz requests; on a fresh game the payload returns 200. Report curl:

```bash
curl -X POST -H 'X-Actor-Id: p1' -H 'Content-Type: application/json' -d '{"player_id": "neutral"}' http://testserver/player/hand/set
```

### `POST /player/tech/toggle-exhaust` — `KeyError: 'player'` (500)

Same `sustain_outside_combat` provider (`src/core/hooks/reactions_combat.py:1170`); state-dependent
(fresh game returns 200). Report curl:

```bash
curl -X POST -H 'X-Actor-Id: p1' -H 'Content-Type: application/json' -d '{"component_id": "promissory_notes", "player_id": "neutral"}' http://testserver/player/tech/toggle-exhaust
```

### `POST /player/{player_id}/edit` — `KeyError: 'player'` (500)

Same `sustain_outside_combat` provider (`src/core/hooks/reactions_combat.py:1170`); state-dependent
(fresh game returns 200). Report curl:

```bash
curl -X POST -H 'X-Actor-Id: p1' -H 'Content-Type: application/json' -d '{}' http://testserver/player/neutral/edit
```

### `GET /transactions/state` — `KeyError: 'p2'` (500)

`src/api/routers/transactions.py:138` reads `state.players[active]` after checking only
`viewer in state.players`; the state had `active_player_id = "p2"` with `"p2"` missing from
`players` (state mutated by earlier fuzz requests — fresh game returns 200). Reproducer query from
the report:

```bash
curl -X GET -H 'X-Actor-Id: p1' 'http://testserver/transactions/state?player=D%C3%A5%C3%B5%C3%88s%C3%98%C2%97j%C2%8F%06%F2%B1%B1%97%C3%AD%C2%87%C3%93'
```
