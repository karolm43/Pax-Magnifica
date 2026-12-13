"""T-0344: chronological playtest contact sheets from sidecars + tiny PNGs.

Eight fake shots (seq 1..8) must tile into 2 sheets of 6 + 2 in time order, captions must
carry seq/phase/activity, a sidecar with console errors must be marked (red caption in the
HTML, an explicit suffix in the caption text), and `index.md` must list every shot.
Rendering is skipped (`render=False`): the grouping/index logic is the unit under test here,
the browser rasterize is the `window_sheets` helper's own covered path.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

from scripts.playtest_sheets import (
    ERROR_COLOUR,
    build_sheets,
    caption_for,
    collect_game,
    failed_request_groups,
    sheet_html,
)

GAME = "official-4p"
ERROR_SEQ = 3


def _tiny_png(path: Path, width: int = 32, height: int = 18) -> None:
    """A header-only PNG: `_png_size` reads the IHDR, nothing decodes the pixels."""
    header = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
    )
    path.write_bytes(header)


def _write_shot(
    root: Path, seq: int, failed_requests: list[dict[str, object]] | None = None
) -> None:
    folder = root / GAME
    folder.mkdir(parents=True, exist_ok=True)
    sidecar = {
        "seq": seq,
        "game": GAME,
        "seed": 340_401,
        "phase": "action" if seq % 2 else "strategy",
        "round": 1 + seq // 4,
        "activeSeat": f"seat-{seq}",
        "lastActivity": {"kind": "note", "text": f"did thing {seq}"},
        # T-0501 window/offer fields: seq 3 (the error shot) also has a window open,
        # seq 4 has offers (one for the viewer seat), seq 6 a reaction pause.
        "pendingWindow": "reaction" if seq == 3 else None,
        "pendingOffers": 2 if seq == 4 else 0,
        "myOffers": 1 if seq == 4 else 0,
        "reactionPause": "pause-key-6" if seq == 6 else None,
        "consoleErrors": ["console: boom"] if seq == ERROR_SEQ else [],
        "failedRequests": failed_requests if failed_requests is not None else [],
        "viewport": {"width": 1920, "height": 1080},
    }
    (folder / f"{seq:06d}.json").write_text(json.dumps(sidecar), encoding="utf-8")
    _tiny_png(folder / f"{seq:06d}.png")


def test_eight_shots_make_two_chronological_sheets(tmp_path: Path) -> None:
    for seq in range(1, 9):
        _write_shot(tmp_path, seq)

    shots = collect_game(tmp_path, GAME)
    assert [shot.seq for shot in shots] == list(range(1, 9))

    built = build_sheets(tmp_path, render=False)
    assert [path.name for path in built[GAME]] == ["sheet_001.png", "sheet_002.png"]

    index = (tmp_path / GAME / "sheets" / "index.md").read_text(encoding="utf-8")
    assert "000001..000006" in index
    assert "000007..000008" in index
    for seq in range(1, 9):
        assert f"{seq:06d}.png" in index
        assert f"{seq:06d}.json" in index
    # Captions contain " | " separators: in the markdown table they must be escaped.
    assert "000001 \\| action" in index
    assert "000001 | action" not in index


def test_captions_carry_seq_phase_and_mark_errors(tmp_path: Path) -> None:
    for seq in range(1, 9):
        _write_shot(tmp_path, seq)
    shots = {shot.seq: shot for shot in collect_game(tmp_path, GAME)}

    clean = shots[1].caption
    assert clean.startswith("000001 | action round 1 | seat-1 | did thing 1")
    assert "CONSOLE ERRORS" not in clean
    assert not shots[1].has_errors

    flagged = shots[ERROR_SEQ]
    assert flagged.has_errors
    assert flagged.error_count == 1
    assert flagged.caption.startswith("000003 | action round 1 | seat-3 | did thing 3")
    assert "CONSOLE ERRORS (1)" in flagged.caption

    first_sheet = sheet_html(1, 2, GAME, [shots[seq] for seq in range(1, 7)])
    assert ERROR_COLOUR in first_sheet  # the red caption
    second_sheet = sheet_html(2, 2, GAME, [shots[7], shots[8]])
    assert ERROR_COLOUR not in second_sheet
    assert "000007" in second_sheet and "000008" in second_sheet


def test_stall_json_is_not_a_shot_but_end_screen_is(tmp_path: Path) -> None:
    _write_shot(tmp_path, 1)
    _write_shot(tmp_path, 2)
    folder = tmp_path / GAME

    # The end-screen shot of seq 2: its own sidecar (own errors) + png.
    end_sidecar = json.loads((folder / "000002.json").read_text(encoding="utf-8"))
    end_sidecar["endScreen"] = True
    end_sidecar["winnerId"] = "seat-2"
    end_sidecar["consoleErrors"] = ["console: late error"]
    (folder / "000002__end.json").write_text(json.dumps(end_sidecar), encoding="utf-8")
    _tiny_png(folder / "000002__end.png")

    # T-0501: the second Victory stage (`__end2`) is a shot too, ordered after `__end`.
    (folder / "000002__end2.json").write_text(json.dumps(end_sidecar), encoding="utf-8")
    _tiny_png(folder / "000002__end2.png")

    # A stall marker carries `seq` in its body but is NOT a shot (no phantom tile).
    stall = {"seq": 2, "lastShot": "000002.png", "shots": 2, "game": GAME, "seed": 340_401}
    (folder / "STALL.json").write_text(json.dumps(stall), encoding="utf-8")

    shots = collect_game(tmp_path, GAME)
    assert [(shot.seq, shot.is_end) for shot in shots] == [
        (1, False),
        (2, False),
        (2, True),
        (2, True),
    ]
    assert [shot.end_stage for shot in shots] == [0, 0, 1, 2]
    assert shots[-2].png_path.name == "000002__end.png"
    assert shots[-2].json_path.name == "000002__end.json"
    assert "END SCREEN" in shots[-2].caption
    assert shots[-1].png_path.name == "000002__end2.png"
    assert shots[-1].json_path.name == "000002__end2.json"
    assert "END SCREEN 2" in shots[-1].caption
    assert shots[-1].has_errors  # the end sidecars' own errors, not seq 2's (empty) ones

    built = build_sheets(tmp_path, render=False)
    assert [path.name for path in built[GAME]] == ["sheet_001.png"]
    index = (folder / "sheets" / "index.md").read_text(encoding="utf-8")
    assert "000002__end.png" in index
    assert "000002__end2.png" in index
    assert "STALL" not in index
    assert ERROR_COLOUR in sheet_html(1, 1, GAME, shots)


def test_failed_requests_group_into_one_line_with_count(tmp_path: Path) -> None:
    # T-0445: the same failed request in two sidecars (query differs) groups into one line
    # with count 2, the query-stripped path, and the first seq seen.
    failed = {
        "method": "POST",
        "url": "/game/action?turn=1",
        "status": 422,
        "detail": "not your turn",
    }
    _write_shot(tmp_path, 1, failed_requests=[failed])
    _write_shot(tmp_path, 2, failed_requests=[{**failed, "url": "/game/action?turn=2"}])
    _write_shot(tmp_path, 3)

    shots = collect_game(tmp_path, GAME)
    groups = failed_request_groups(shots)
    assert len(groups) == 1
    request, count, first_seq = groups[0]
    assert (request.method, request.url, request.status, request.detail) == (
        "POST",
        "/game/action",
        422,
        "not your turn",
    )
    assert count == 2
    assert first_seq == 1

    build_sheets(tmp_path, render=False)
    index = (tmp_path / GAME / "sheets" / "index.md").read_text(encoding="utf-8")
    assert "## Failed requests" in index
    assert index.count("/game/action") == 1
    assert "| POST | `/game/action` | 422 | not your turn | 2 | 000001 |" in index
    assert "turn=1" not in index and "turn=2" not in index


def test_failed_request_detail_newlines_backticks_and_pipes_are_neutralised(
    tmp_path: Path,
) -> None:
    # A server detail carrying a newline, backticks and a pipe must not break the
    # markdown table row (or close the code span) in index.md.
    _write_shot(
        tmp_path,
        1,
        failed_requests=[
            {
                "method": "POST",
                "url": "/game/action",
                "status": 422,
                "detail": "bad `code`\nsecond | pipe",
            }
        ],
    )
    build_sheets(tmp_path, render=False)
    index = (tmp_path / GAME / "sheets" / "index.md").read_text(encoding="utf-8")
    assert "| POST | `/game/action` | 422 | bad 'code' second \\| pipe | 1 | 000001 |" in index
    assert "`code`" not in index
    assert "bad `code`\nsecond" not in index


def test_caption_for_without_activity_or_errors() -> None:
    assert caption_for({"seq": 42, "phase": "agenda", "round": 2}, ()) == (
        "000042 | agenda round 2 | - | -"
    )


def test_caption_carries_window_offer_and_pause_fields(tmp_path: Path) -> None:
    # T-0501: the sidecar's window type, offer counts and pause key reach the caption;
    # a present-but-zero offer count still shows (old sidecars without the fields do not).
    for seq in range(1, 9):
        _write_shot(tmp_path, seq)
    shots = {shot.seq: shot for shot in collect_game(tmp_path, GAME)}

    assert "window reaction" in shots[3].caption
    assert "offers 0 (mine 0)" in shots[1].caption
    assert "offers 2 (mine 1)" in shots[4].caption
    assert "pause pause-key-6" in shots[6].caption
    assert "window" not in shots[4].caption
    assert "pause" not in shots[4].caption

    full = caption_for(
        {
            "seq": 7,
            "phase": "action",
            "round": 2,
            "activeSeat": "seat-7",
            "lastActivity": {"kind": "note", "text": "did thing 7"},
            "pendingWindow": "space_cannon",
            "pendingOffers": 3,
            "myOffers": 1,
            "reactionPause": "r5:combat",
        },
        (),
    )
    assert full == (
        "000007 | action round 2 | seat-7 | did thing 7"
        " | window space_cannon | offers 3 (mine 1) | pause r5:combat"
    )

    # Absent or null fields (a pre-T-0501 sidecar) leave the plain caption untouched.
    plain = caption_for(
        {
            "seq": 7,
            "phase": "action",
            "round": 2,
            "pendingWindow": None,
            "pendingOffers": None,
            "reactionPause": None,
        },
        (),
    )
    assert plain == "000007 | action round 2 | - | -"
