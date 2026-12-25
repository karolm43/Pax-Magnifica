"""Dźwięk (prezentacja): spis plików audio (``/audio/manifest``) i domy graczy (``/audio/homes``).
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import config
from src.api.app import create_app
from src.api.routers.audio import build_manifest
from src.core.board_graph import home_positions_by_player
from src.core.event_store import EventStore
from src.core.game_state import GameState, PlayerState, SystemState
from src.core.registry import StaticDataRegistry


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")


def test_manifest_lists_only_audio_files_by_folder(tmp_path: Path) -> None:
    _touch(tmp_path / "voices" / "sol" / "battle1.mp3")
    _touch(tmp_path / "voices" / "sol" / "homedefense.mp3")
    _touch(tmp_path / "voices" / "sol" / "readme.txt")
    _touch(tmp_path / "voices" / "transmissions" / "transmission1.mp3")
    _touch(tmp_path / "voices" / "empty" / "notes.txt")
    _touch(tmp_path / "music" / "loose.ogg")
    _touch(tmp_path / "music" / "bitwa" / "a.mp3")
    _touch(tmp_path / "extra" / "sfx" / "ui" / "click.ogg")
    _touch(tmp_path / "extra" / "sfx" / "ui" / "LICENSE.txt")

    manifest = build_manifest(tmp_path)

    assert manifest == {
        "voices": {"sol": ["battle1.mp3", "homedefense.mp3"]},
        "transmissions": ["transmission1.mp3"],
        "music": {"": ["loose.ogg"], "bitwa": ["a.mp3"]},
    }


def test_manifest_without_folders_is_empty(tmp_path: Path) -> None:
    assert build_manifest(tmp_path) == {
        "voices": {},
        "transmissions": [],
        "music": {},
    }


# The 14 interface sound roles (frontend `UI_SOUND_ROLES` in uiSounds.ts):
# exactly one shipped WAV per role in assets/extra/sfx/ui/.
UI_ROLES = {
    "activate",
    "click",
    "close",
    "confirm",
    "draw",
    "drop",
    "error",
    "hover",
    "notify",
    "select",
    "tech",
    "toggleOff",
    "toggleOn",
    "turn",
}


def test_every_ui_role_has_its_file() -> None:
    ui_dir = Path(__file__).parent.parent / "assets" / "extra" / "sfx" / "ui"
    files = {p.stem: p.suffix for p in ui_dir.iterdir() if p.is_file()}
    assert set(files) == UI_ROLES
    assert set(files.values()) == {".wav"}


def test_manifest_endpoint_reads_assets_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _touch(tmp_path / "voices" / "hacan" / "joke1.mp3")
    monkeypatch.setattr(config, "ASSETS_DIR", tmp_path)

    client = TestClient(create_app(store=EventStore(":memory:")))
    resp = client.get("/audio/manifest")

    assert resp.status_code == 200
    assert resp.json()["voices"] == {"hacan": ["joke1.mp3"]}


def test_homes_endpoint_answers_for_current_game() -> None:
    client = TestClient(create_app(store=EventStore(":memory:")))
    resp = client.get("/audio/homes")
    assert resp.status_code == 200
    assert isinstance(resp.json(), dict)


def test_home_positions_by_player_splits_homes_per_owner() -> None:
    registry = StaticDataRegistry()
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", home_position="103"),
            # Creuss: slot trzyma bramę (17), prawdziwy dom to kafelek 51 poza planszą.
            "p2": PlayerState(player_id="p2", color="blue", faction="ghost", home_position="106"),
        },
        systems={
            "103": SystemState(position="103", system_id="01"),
            "106": SystemState(position="106", system_id="17"),
            "tl": SystemState(position="tl", system_id="51"),
        },
    )

    homes = home_positions_by_player(state, registry)

    assert homes == {"p1": ["103"], "p2": ["tl"]}


def test_network_guest_reads_manifest_before_joining_but_not_homes() -> None:
    """Menu gościa (przed dołączeniem) gra motyw — spis plików jest jawny, domy graczy nie."""
    app = create_app(store=EventStore(":memory:"), network=True, host_token="host-token")
    remote = {"X-Forwarded-For": "10.147.17.5"}
    client = TestClient(app)
    assert client.get("/audio/manifest", headers=remote).status_code == 200
    assert client.get("/audio/homes", headers=remote).status_code == 401


@pytest.mark.parametrize("mode", ["local", "network", "public"])
def test_sound_candidates_are_never_served(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    """T-0884: licensed audio in the local ``ui_candidates`` folder leaves this computer under
    no spelling of its path, while its neighbours are served as before."""
    sfx = tmp_path / "extra" / "sfx"
    _touch(sfx / "ui" / "click.wav")
    _touch(sfx / "ui_candidates" / "deep" / "raw.wav")
    monkeypatch.setattr(config, "ASSETS_DIR", tmp_path)
    client = TestClient(
        create_app(
            store=EventStore(":memory:"), network=mode == "network", public=mode == "public"
        )
    )
    spellings = [
        "ui_candidates/deep/raw.wav",
        "%75i_candidates/deep/raw.wav",
        "ui_candidates%2Fdeep%2Fraw.wav",
        "ui/%2e%2e/ui_candidates/deep/raw.wav",
        "ui/..%2Fui_candidates/deep/raw.wav",
        "ui_candidates//deep/./raw.wav",
    ]
    if sys.platform == "win32":
        spellings += [
            "UI_Candidates/DEEP/raw.WAV",
            "ui_candidates%5Cdeep%5Craw.wav",
            "ui%5C..%5Cui_candidates%5Cdeep%5Craw.wav",
            "ui_candidates./deep/raw.wav",
            "ui_candidates%20/deep/raw.wav",
            "ui_candidates/deep/raw.wav::$DATA",
        ]
        buffer = ctypes.create_unicode_buffer(512)
        ctypes.windll.kernel32.GetShortPathNameW(str(sfx / "ui_candidates"), buffer, 512)
        spellings.append(f"{Path(buffer.value).name}/deep/raw.wav")  # UI_CAN~1 where it exists
    for spelling in spellings:
        assert client.get(f"/static/extra/sfx/{spelling}").status_code == 404, spelling
    assert client.get("/static/extra/sfx/ui/click.wav").status_code == 200
