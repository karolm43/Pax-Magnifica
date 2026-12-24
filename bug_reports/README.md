# Bug reports — how to report, find and promote one

Every player can click **Bug** in the game header: the browser sends a screenshot of that
player's view, a short description and the current game state to the host. The host's backend
writes the report to `bug_reports/` on the host's disk (that folder is git-ignored — never
commit it). This file explains where a report lands and how to turn it into a permanent
regression test.

## What a report contains

One folder per report, named `<YYYY-MM-DD_HH-MM-SS>_<reporter>`:

| File | Contents |
| --- | --- |
| `report.md` | Reporter, round / phase / active player, save file, browser, the description, console errors and the last 20 history steps (`seq`, label, author) |
| `history.json` | The same steps as data: `[{"seq", "label", "author"}]`, oldest first |
| `state.json` | The full `GameState` at the moment of the report (the readable snapshot) |
| `client.json` | Reporter plus raw client data (URL, window size, recent console errors) |
| `screenshot.png` | The player's view, when the browser managed to capture it |

`state.json` is a **state snapshot, not an action log**: the loop restores the exact state, it
never replays the player's clicks. The map is not part of `GameState`, so a loaded report stands
on the demo map (“Load game”-style state only).

## Looking at reports

- `GET /bug-report` lists report ids newest first, with the reporter and the head of the
  description. Host only: a description may quote private information (503 when the server
  has no reports folder).
- `POST /bug-report/<report_id>/load` reopens that report in the running game. It is host-only
  and swaps the whole game file like “Load game”, so it is refused (409) in a network game —
  load it on the host's local server. The first load builds `state.db` next to `state.json`
  (a normal `EventStore` save read by the same migration path as a saved game).
- A new route needs a backend restart before it is served.

## Promoting a report to a regression case

```bash
uv run python scripts/bug_case.py bug_reports/<report_dir> <slug>
```

This copies `state.json`, `history.json` and `report.md` (no screenshot) to
`tests/fixtures/bug_cases/<slug>/`. Then write the specific assertion — a test under `tests/`
that names the slug, usually in `tests/bug_cases/`:

```python
from tests.bug_cases.harness import legal_moves, load_case

def test_warfare_card_stuck() -> None:
    client, state = load_case("warfare-card-stuck")
    with client:
        assert state.active_player_id == "p1"
        assert [a.kind for a in legal_moves(client, state, "p1")] == ["turn_pass"]
```

`tests/bug_cases/test_bug_cases.py` runs the generic checks for every fixture folder (the state
loads, keeps the fuzz invariants, and some seat can act) and fails if a folder is not named in a
specific test. The example fixture `example-action-phase` shows the layout; a real promoted
report replaces it.
