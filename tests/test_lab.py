"""Card lab (T-0281): flow scenarios leave loadable saves; ``/lab`` lists and loads them.

The lab is built the same way the operator builds it - ``tests/lab_build.py`` runs one small flow
file with ``CUSTODIAN_LAB_DIR`` set - then served by a real app. The load must put the game at the
moment the scenario first looked for the component: the right phase, the right active player and
the offer of the card that scenario covers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.registry import StaticDataRegistry
from tests import lab_build
from tests.factions.flow_harness import LAB_ENV_VAR, lab_root_from_env
from tests.setup_helpers import enter_client

FLOW_FILE = "tests/factions/test_flows_sardakk.py"
"""One small flow file: every scenario in it reaches a player-facing helper."""

COMPONENT = "leaders:sardakkagent"
"""``@covers`` key of the T'ro scenario (``test_flows_sardakk.py``): an offer ends the turn."""

REMOTE = {"X-Forwarded-For": "10.147.17.5"}  # a player from another computer (through the proxy)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def lab(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A real lab build of one flow file into a temporary folder (no repo writes)."""
    root = tmp_path_factory.mktemp("lab")
    lab_build.reset(root)
    assert lab_build.run(root, targets=(FLOW_FILE,), jobs=None) == 0, "the lab flow run failed"
    lab_build.merge(root)
    return root


def _client(lab: Path, registry: StaticDataRegistry, **extra: Any) -> TestClient:
    """A real app serving ``lab`` (``network=True`` makes ``require_host`` meaningful)."""
    return enter_client(
        create_app(registry=registry, store=EventStore(":memory:"), lab_dir=lab, **extra)
    )


def test_lab_lists_a_save_for_every_covered_component(
    lab: Path, registry: StaticDataRegistry
) -> None:
    client = _client(lab, registry)
    listing = client.get("/lab")
    assert listing.status_code == 200, listing.text
    index = listing.json()
    assert COMPONENT in index
    entry = index[COMPONENT][0]
    assert set(entry) == {"file", "test", "seat", "content", "name"}
    assert entry["test"].startswith(f"{FLOW_FILE}::")
    assert entry["content"] in ("official", "pax-1.1")
    assert entry["seat"]
    assert (lab / entry["file"]).is_file()


def test_lab_load_puts_the_game_at_the_usable_moment(
    lab: Path, registry: StaticDataRegistry
) -> None:
    index = json.loads((lab / lab_build.INDEX_FILE).read_text(encoding="utf-8"))
    entry = index[COMPONENT][0]
    client = _client(lab, registry)
    loaded = client.post("/lab/load", json={"component_key": COMPONENT})
    assert loaded.status_code == 200, loaded.text
    assert loaded.json() == {"seat": entry["seat"], "content": entry["content"]}
    state = client.get("/state").json()["state"]
    assert state["phase"] == "ACTION"
    assert state["active_player_id"] == entry["seat"]
    offers = client.get("/offers", params={"player_id": entry["seat"]}).json()["offers"]
    assert any("T'ro" in offer["name"] for offer in offers), offers


def test_the_lab_save_stays_original(
    lab: Path, registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """T-0895: play goes into a copy, so "Try it" always starts at the same moment."""
    entry = json.loads((lab / lab_build.INDEX_FILE).read_text(encoding="utf-8"))[COMPONENT][0]
    original = (lab / entry["file"]).read_bytes()
    client = _client(lab, registry, saves_dir=tmp_path / "saves")
    saves = [save["name"] for save in client.get("/saves").json()["saves"]]
    moments: list[Any] = []
    for _ in range(3):
        assert client.post("/lab/load", json={"component_key": COMPONENT}).status_code == 200
        moments.append(client.get("/state").json())
        played = client.post("/god-mode/patch", json={"round_number": 7})
        assert played.status_code == 200, played.text
        assert client.get("/state").json()["state"]["round_number"] == 7
    assert moments[0] == moments[1] == moments[2]
    assert (lab / entry["file"]).read_bytes() == original
    assert [save["name"] for save in client.get("/saves").json()["saves"]] == saves


def test_lab_unknown_component_is_404(lab: Path, registry: StaticDataRegistry) -> None:
    client = _client(lab, registry)
    unknown = client.post("/lab/load", json={"component_key": "leaders:nope"})
    assert unknown.status_code == 404, unknown.text
    beyond = client.post("/lab/load", json={"component_key": COMPONENT, "index": 99})
    assert beyond.status_code == 404, beyond.text


def test_lab_load_is_host_only(lab: Path, registry: StaticDataRegistry) -> None:
    """Loading swaps the whole game file, like "Load game" (RULES.md 44.4): host only."""
    client = _client(lab, registry, network=True)
    assert client.post("/lobby/open").status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ola"}, headers=REMOTE).json()
    guest = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}
    refused = client.post("/lab/load", json={"component_key": COMPONENT}, headers=guest)
    assert refused.status_code == 403, refused.text


def test_lab_load_is_refused_in_a_network_game(lab: Path, registry: StaticDataRegistry) -> None:
    """A lab save carries the test game's synthetic seats: loading it would unseat live guests."""
    client = _client(lab, registry, network=True)
    refused = client.post("/lab/load", json={"component_key": COMPONENT})
    assert refused.status_code == 409, refused.text
    assert "network" in refused.json()["detail"].lower()


def test_lab_build_refuses_a_foreign_folder(tmp_path: Path) -> None:
    """``python -m tests.lab_build saves`` must never wipe the player's real saves."""
    saves = tmp_path / "saves"
    saves.mkdir()
    real = saves / "game-20261209-120000.db"
    real.write_bytes(b"the player's game")
    with pytest.raises(ValueError, match="not a card lab build"):
        lab_build.reset(saves)
    assert real.is_file(), "a real save was deleted"


def test_lab_build_clears_its_own_folder(tmp_path: Path) -> None:
    root = tmp_path / "lab"
    lab_build.reset(root)  # an empty folder is ours; the reset leaves the marker
    assert (root / lab_build.LAB_MARKER).is_file()
    stale = root / "leaders__x__scenario.db"
    stale.write_bytes(b"x")
    lab_build.reset(root)
    assert not stale.exists()


def _lab_with_index(tmp_path: Path, rows: object) -> Path:
    """A folder with a hand-written ``index.json`` (a malformed or hostile lab)."""
    root = tmp_path / "lab"
    root.mkdir()
    (root / lab_build.INDEX_FILE).write_text(json.dumps(rows), encoding="utf-8")
    return root


def test_lab_malformed_index_is_422(tmp_path: Path, registry: StaticDataRegistry) -> None:
    root = _lab_with_index(tmp_path, {"leaders:x": [{"file": "a.db"}]})  # no test/name
    client = _client(root, registry)
    assert client.get("/lab").status_code == 422
    assert client.post("/lab/load", json={"component_key": "leaders:x"}).status_code == 422


def test_lab_entry_outside_the_folder_is_422(tmp_path: Path, registry: StaticDataRegistry) -> None:
    row = {"file": "../evil.db", "test": "t", "name": "n", "seat": "p1", "content": "official"}
    client = _client(_lab_with_index(tmp_path, {"leaders:x": [row]}), registry)
    refused = client.post("/lab/load", json={"component_key": "leaders:x"})
    assert refused.status_code == 422, refused.text


def test_lab_unreadable_save_is_422(tmp_path: Path, registry: StaticDataRegistry) -> None:
    row = {"file": "broken.db", "test": "t", "name": "n", "seat": "p1", "content": "official"}
    root = _lab_with_index(tmp_path, {"leaders:x": [row]})
    (root / "broken.db").write_bytes(b"not a database")
    client = _client(root, registry)
    refused = client.post("/lab/load", json={"component_key": "leaders:x"})
    assert refused.status_code == 422, refused.text


def test_lab_without_a_folder_is_empty(tmp_path: Path, registry: StaticDataRegistry) -> None:
    client = _client(tmp_path / "no-lab", registry)
    assert client.get("/lab").json() == {}


def test_harness_is_off_without_the_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(LAB_ENV_VAR, raising=False)
    assert lab_root_from_env() is None
    monkeypatch.setenv(LAB_ENV_VAR, "0")
    assert lab_root_from_env() is None
