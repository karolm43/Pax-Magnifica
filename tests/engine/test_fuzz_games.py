"""Mały zestaw fuzzera (``tests/engine/fuzz.py``): losowe partie botów nie wysypują się.

Duża próba poza pytest: ``uv run python -m tests.engine.fuzz --games 300``. Tu kilka stałych
ziaren (powtarzalnie). Luki znalezione fuzzerem mają osobne testy celowane
(``test_actions_parity``: produkcja z Construction, okno FLEET_POOL).
"""

from __future__ import annotations

import json
import math
import shutil
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import actor, cooperative, rules_hooks, triggers, variants
from src.core.event_store import EventStore, SnapshotDraft
from src.core.game_state import (
    ActiveCombat,
    ExplorationState,
    GameState,
    InvasionState,
    PendingOffer,
    ProductionGrant,
)
from src.core.registry import StaticDataRegistry
from tests.engine.driver import BotTable
from tests.engine.fuzz import (
    DEAL_SLICE,
    WINDOW_SURFACES,
    GameResult,
    _claim_slot,
    _rotate_relic_deck,
    check_invariants,
    decision_window,
    load_corpus,
    main,
    playable_factions,
    record_failures,
    run_game,
    write_window_index,
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


# Seed 11 plays a full slow game (260 steps, T-0700): at the default ``web_data_every=1`` the
# heavy probe (JSON round-trip + web-data, fuzz.py ``_Probe``) runs EVERY step - thinning it
# would blind this seed to the setup round-trip class T-0699 fixed, so full probing stays and
# only the timeout grows. Measured isolated runtime 379.6 s (2026-12-17, ``run_game`` seed 11,
# rounds=2, failure=None) exceeds the global 300 s timeout (pyproject.toml) - a slow game, not
# a hang - hence the per-param timeout 1500 s ~= 4x measured, with xdist headroom (760 s still
# expired under -n auto load, T-0863 attempt 2: worker crash, not a failure). Seed 1 isolated
# ~140-190 s likewise exceeds the global mark under full-suite contention - 900 s.
@pytest.mark.parametrize(
    "seed",
    [
        pytest.param(1, marks=pytest.mark.timeout(900), id="1"),
        pytest.param(2, id="2"),
        pytest.param(11, marks=pytest.mark.timeout(1500), id="11"),
        pytest.param(125, id="125"),
    ],
)
def test_random_bots_game_survives(registry: StaticDataRegistry, seed: int) -> None:
    # 2 rundy: smoke w zwykłym zestawie ma być szybki; duża próba poza pytest.
    result = run_game(registry, seed, rounds=2)

    assert result.failure is None, result.failure
    assert result.rounds == 2
    # The generator's default move must be one core accepts (audit H9: rejection stats).
    assert dict(result.first_rejected) == {}, result.first_rejected_examples


def test_a_seed_reproduces_the_whole_game(registry: StaticDataRegistry) -> None:
    """``/game/new`` takes the seed too, so the same seed replays the same game (audit H9)."""
    first = run_game(registry, 2, rounds=2, scenario="random")
    second = run_game(registry, 2, rounds=2, scenario="random")

    assert first.failure is None and second.failure is None
    assert (first.steps, first.factions, first.map_string) == (
        second.steps, second.factions, second.map_string
    )
    assert first.kinds == second.kinds


def test_rounds_below_one_are_rejected(registry: StaticDataRegistry) -> None:
    """``--rounds 0`` ended a game before it started, so a corpus replay was always 'OK'."""
    with pytest.raises(ValueError, match="rounds"):
        run_game(registry, 1, rounds=0)


def test_corpus_entry_without_rounds_uses_the_scenario_default() -> None:
    results = [
        GameResult(
            seed=9, factions=[], scenario="combat", failure="boom",
            resolved={"rounds": 6}, params={"scenario": "combat", "rounds": None, "illegal": 0.2},
        )
    ]
    path = Path(tempfile.mkdtemp()) / "seeds.json"

    assert record_failures(results, None, path) == 1

    entry = load_corpus(path)[0]
    assert entry["rounds"] == 6  # the resolved count, never 0
    assert entry["params"] == {"illegal": 0.2}


def test_replay_file_reruns_a_bundle(registry: StaticDataRegistry) -> None:
    bundle = Path(tempfile.mkdtemp()) / "bundle.json"
    bundle.write_text(
        json.dumps({
            "seed": 2, "scenario": "random",
            "params": {"scenario": "random", "rounds": None},
            "resolved": {"rounds": 2},
        }),
        encoding="utf-8",
    )

    assert main(["--replay-file", str(bundle), "--out", str(bundle.parent)]) == 0


def test_fuzz_pool_is_the_setup_pool(registry: StaticDataRegistry) -> None:
    pool = playable_factions(registry)

    assert "sol" in pool
    assert "neutral" not in pool


# Seed 1 measured 188.50s at -n4 (seed 2: 53.21s, no mark); timeout ~2.5x (T-0700 A3).
@pytest.mark.parametrize(
    "seed",
    [pytest.param(1, marks=pytest.mark.timeout(475), id="1"), pytest.param(2, id="2")],
)
def test_pax_bots_game_survives(pax_registry: StaticDataRegistry, seed: int) -> None:
    """PAX 1.0 cards, decks and errata go through the same fuzz invariants (T-0184)."""
    result = run_game(
        pax_registry, seed, rounds=2, scenario="mixed", content_set=variants.PAX
    )

    assert result.failure is None, result.failure
    assert result.rounds == 2
    assert result.content_set == variants.PAX
    assert dict(result.first_rejected) == {}, result.first_rejected_examples


def test_pax_fuzz_game_runs_on_the_pax_content_set(pax_registry: StaticDataRegistry) -> None:
    """The driver really opens a ``pax-1.1`` game: state and deck carry PAX components."""
    table = BotTable(pax_registry, ["sol", "hacan", "xxcha"], seed=3, pax=True)

    state = table.state
    assert state.decks.content_set == variants.PAX
    assert state.decks.pax_shard_copies is not None
    # At least one relic the PAX manifest replaced/added is in the PAX relic deck (the deck ids
    # are official where the erratum overwrites a component in place).
    pax_relics = {
        key.partition(":")[2]
        for key in pax_registry.variant_replaced
        if key.startswith("relics:")
    }
    assert pax_relics, "the PAX registry replaced no relic"
    assert pax_relics & set(state.decks.relic_deck)


def test_record_failures_keeps_the_pax_content_set() -> None:
    """A PAX failure seed replays on PAX: the corpus entry names its content set (T-0184)."""
    results = [
        GameResult(
            seed=5, factions=[], scenario="mixed", content_set=variants.PAX,
            failure="boom", resolved={"rounds": 2}, params={},
        )
    ]
    path = Path(tempfile.mkdtemp()) / "seeds.json"

    assert record_failures(results, None, path) == 1

    entry = load_corpus(path)[0]
    assert entry["content"] == "pax"
    assert entry["rounds"] == 2


def test_window_surfaces_are_web_data_fields(registry: StaticDataRegistry) -> None:
    """Every surface the dump keys on is a field the web-data document actually emits.

    The names are the ones the frontend dispatches on (``gameState.<field>``, see
    ``web_game._build_game_state`` and ``domains/tutorial/gameNeed.ts``); a rename in the API
    must fail here, not silently key snapshots under a field nobody reads.
    """
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    viewer = next(iter(table.state.players))

    resp = table.client.get(
        "/api/public/game/fuzz/web-data", params={"viewing_player": viewer}
    )

    assert resp.status_code == 200, resp.text
    emitted = set(resp.json()["gameState"])
    assert set(WINDOW_SURFACES) <= emitted, sorted(set(WINDOW_SURFACES) - emitted)


def test_window_key_follows_the_actor_urgency_order(registry: StaticDataRegistry) -> None:
    """The key is the surface ``core.actor.describe_wait_reasons`` asks about first (T-0252).

    Two states that show two windows at once prove the order: a production grant blocks before a
    running combat, and exploration is asked before invasion (the elif chain in actor.py).
    """
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    other = next(p for p in state.players if p != pid)
    position = state.active_system or sorted(state.systems)[0]
    state.setup = None
    state.pending_offers = []
    state.pending_window = None

    state.production_grant = ProductionGrant(player_id=pid, position=position)
    state.active_combat = ActiveCombat(
        kind="space", position=position, attacker=pid, defender=other
    )
    first = next(r for r in actor.describe_wait_reasons(state, registry) if r.blocking)
    window = decision_window(state, registry)

    assert first.reason_code == "produce"
    assert window is not None
    assert "productionGrant" in window.segment, window.key

    state.production_grant = None
    state.active_combat = None
    state.exploration = ExplorationState(player_id=pid, position=position)
    state.invasion = InvasionState(position=position, attacker=pid)
    first = next(r for r in actor.describe_wait_reasons(state, registry) if r.blocking)
    window = decision_window(state, registry)

    assert first.reason_code == "explore"
    assert window is not None
    assert "activeExploration" in window.segment, window.key


def test_window_key_names_a_deal_behind_its_reaction_window(
    registry: StaticDataRegistry,
) -> None:
    """A requested cooperative effect keeps its class behind the REACTION window (T-0308).

    ``cooperative.request`` adds the deal offer through ``triggers.add_offer``, which opens a
    REACTION ``pending_window``: the window is the primary surface, so before T-0308 the key
    lost the deal card and the sweep never photographed it.
    """
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    other = next(p for p in state.players if p != pid)
    state.setup = None
    state.pending_offers = []
    state.pending_window = None
    offer = PendingOffer(
        id="of-deal",
        player_id=pid,
        event="boost",
        moment="request",
        hook_seq=cooperative.COMPONENT_HOOK,
        label="Deal",
        ctx={cooperative.DEAL: {
            "boost": "aetherpassage", "requester": other, "owner": pid,
            "source": "technologies:pi", "trade_goods": 1, "commodities": 0,
            "debt_tokens": 0, "accepted": False, "at": 1.0,
        }},
    )
    triggers.add_offer(state, offer)

    window = decision_window(state, registry)

    assert window is not None, "the deal offer opens a decision window"
    assert window.segment.get("pendingOffers") == "deal", window.key
    assert window.segment.get("pendingWindow") == "REACTION", window.key


def test_window_key_names_the_predictive_intelligence_pools_offer(
    registry: StaticDataRegistry,
) -> None:
    """The token-pool offer is keyed ``pendingOffers=pools`` (T-0308).

    The offer inputs are keyed by the VALUES of ``OffersModal.POOL_KEYS`` (tactical / fleet /
    strategic), not the letters, and its REACTION window would otherwise be the only surface.
    """
    hook = next(
        h for h in rules_hooks.all_hooks()
        if h.covers == "technologies:pi" and h.inputs is not None
    )
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    state.setup = None
    state.pending_offers = []
    state.pending_window = None
    offer = PendingOffer(
        id="of-pools",
        player_id=pid,
        event="turn",
        moment="end",
        hook_seq=hook.seq,
        label=hook.label,
        ctx={"player": pid},
    )
    triggers.add_offer(state, offer)

    window = decision_window(state, registry)

    assert window is not None, "the pools offer opens a decision window"
    assert window.segment.get("pendingOffers") == "pools", window.key


def test_window_key_of_a_plain_offer_is_unchanged_behind_a_reaction_window(
    registry: StaticDataRegistry,
) -> None:
    """A generic form offer adds no segment: windows without deal / pools keep the old key."""
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    state.setup = None
    state.pending_offers = []
    state.pending_window = None
    triggers.add_offer(state, PendingOffer(
        id="of-plain", player_id=pid, event="turn", moment="end", hook_seq=-2,
        label="Test offer",
    ))

    window = decision_window(state, registry)

    assert window is not None
    assert window.key == "pendingWindow=REACTION", window.key
    assert "pendingOffers" not in window.segment, window.key


@pytest.mark.timeout(900)  # a full game at web_data_every=1; the global 300 s expired under load
def test_dump_windows_writes_a_loadable_snapshot(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """T-0252: ``--dump-windows`` leaves a real decision window ``/saves/load`` opens."""
    result = run_game(registry, 1, rounds=2, scenario="mixed", dump_windows=tmp_path)

    assert result.failure is None, result.failure
    index_path = write_window_index(tmp_path, "official", [result])
    index = json.loads(index_path.read_text(encoding="utf-8"))
    assert index["keys"], "no decision window was reached"
    # A real window save, not the setup snapshot of step 0.
    wanted = [
        key for key in index["keys"]
        if key.startswith(("pendingOffers=", "pendingWindow=", "heldPlay", "reactionPause="))
    ]
    assert wanted, sorted(index["keys"])
    key = wanted[0]
    entry = index["keys"][key]
    assert entry["files"], entry
    assert entry["seat"], entry
    assert entry["segments"], entry
    assert entry["step"] > 0, entry
    name = entry["files"][0]
    assert (tmp_path / "official" / name).is_file()

    # The real load path: POST /saves/load reads the file through the SaveManager.
    saves = tmp_path / "saves"
    saves.mkdir()
    shutil.copy2(tmp_path / "official" / name, saves / name)
    app = create_app(registry=registry, saves_dir=saves)
    client = TestClient(app)

    resp = client.post("/saves/load", json={"name": name})

    assert resp.status_code == 200, resp.text
    loaded = app.state.ctx.service.current_state()
    assert loaded.players, "the loaded save has no players"
    assert entry["seat"] in loaded.players
    # A non-setup primary surface implies setup is over: a real decision window, not step 0.
    assert loaded.setup is None


# ~221 s isolated; exceeds the global 300 s timeout under xdist contention (T-0700).
@pytest.mark.timeout(900)
def test_deal_rotation_hands_out_every_action_card(registry: StaticDataRegistry) -> None:
    """T-0252: over seeds 1..K every action card is dealt, and the invariants stay green."""
    probe = BotTable(registry, ["sol", "hacan", "xxcha"])
    all_cards = set(probe.state.decks.action_card_deck)
    all_relics = set(probe.state.decks.relic_deck)
    assert all_cards, "the official action-card deck is empty"
    assert all_relics, "the official relic deck is empty"
    rounds = math.ceil(len(all_cards) / DEAL_SLICE)

    dealt: set[str] = set()
    relic_dealt: set[str] = set()
    for seed in range(1, rounds + 1):
        result = run_game(registry, seed, rounds=1, deal_rotation=True)
        assert result.failure is None, result.failure
        for cards in result.dealt_cards.values():
            dealt.update(cards)
        for relics_here in result.dealt_relics.values():
            relic_dealt.update(relics_here)

    assert dealt == all_cards, sorted(all_cards - dealt)
    assert relic_dealt == all_relics, sorted(all_relics - relic_dealt)

    # A seeded game that actually plays a round still passes every invariant.
    played = run_game(registry, 1, rounds=2, deal_rotation=True)
    assert played.failure is None, played.failure


@pytest.mark.timeout(900)  # a full game at web_data_every=1; the global 300 s expired under load
def test_deal_rotation_resolves_each_gain(registry: StaticDataRegistry) -> None:
    """Dealt relics are gained one at a time, each gain's offers resolved (T-0252 review).

    Seed 63 used to place a fifth Naalu mech: the harness batched five relic gains, so five
    mandatory Iconoclast offers were created while the mech supply was still full - a state no
    real game can reach. With one gain resolved through the API before the next, the supply
    invariant holds.
    """
    result = run_game(
        registry, 63, rounds=2, scenario="late", deal_rotation=True, faction="yin"
    )

    assert result.failure is None, result.failure
    assert result.dealt_relics, "the rotation dealt no relic"


def test_relic_rotation_keeps_copy_numbers_with_their_slots(
    pax_registry: StaticDataRegistry,
) -> None:
    """Rotating the relic deck must move ``relic_copy_queue`` with the slots (PAX Shard).

    ``ensure_relic_deck`` numbers the repeated Shard copies in deck order and the drawer pops
    them in that order; a plain list rotation would give a slot the wrong physical copy number.
    """

    def slot_numbers(
        deck: list[str], queues: dict[str, list[int]]
    ) -> list[tuple[str, int | None]]:
        cursors: dict[str, int] = {}
        pairs: list[tuple[str, int | None]] = []
        for card in deck:
            pool = queues.get(card)
            if pool:
                index = cursors.get(card, 0)
                pairs.append((card, pool[index]))
                cursors[card] = index + 1
            else:
                pairs.append((card, None))
        return pairs

    table = BotTable(pax_registry, ["sol", "hacan", "xxcha"], seed=3, pax=True)
    state = table.state.clone()
    deck = list(state.decks.relic_deck)
    queues = {rid: list(numbers) for rid, numbers in state.decks.relic_copy_queue.items()}
    before = slot_numbers(deck, queues)
    shards = [index for index, (card, _n) in enumerate(before) if card == "shard"]
    assert len(shards) >= 2, "PAX must have at least two Shard slots in the deck"

    offset = (shards[0] + 1) % len(deck)  # split the Shard slots: their order must swap
    _rotate_relic_deck(state, offset)

    after = slot_numbers(state.decks.relic_deck, state.decks.relic_copy_queue)
    moved = {(index - offset) % len(deck): before[index] for index in range(len(deck))}
    assert after == [moved[index] for index in range(len(deck))]
    shard_before = [n for card, n in before if card == "shard" and n is not None]
    shard_after = [n for card, n in after if card == "shard" and n is not None]
    # The offset splits the Shard slots, so a queue left behind would reuse the old order.
    assert shard_after != shard_before
    assert sorted(shard_after) == sorted(shard_before)


def test_claim_slot_caps_one_key_at_two(tmp_path: Path) -> None:
    """Two workers/file slots per key; a third claim is refused (no unbounded snapshot files)."""
    first = _claim_slot(tmp_path, "stem")
    second = _claim_slot(tmp_path, "stem")

    assert first is not None and second is not None
    assert first != second
    assert _claim_slot(tmp_path, "stem") is None

    for claim in (first, second):
        claim.unlink()


def test_window_index_groups_by_content_and_drops_broken_saves(tmp_path: Path) -> None:
    """The merge writes each content folder it actually got and keeps only readable saves."""
    for content in ("official", "pax"):
        (tmp_path / content).mkdir()

    def save(path: Path) -> None:
        store = EventStore(path)
        try:
            store.commit_many([SnapshotDraft(GameState(), "test")])
        finally:
            store.close()

    save(tmp_path / "official" / "good.db")
    save(tmp_path / "pax" / "flow.db")
    (tmp_path / "official" / "bad.db").write_bytes(b"not an EventStore")

    def entry(name: str, content: str) -> dict[str, object]:
        return {
            "file": name, "content": content, "seed": 1, "scenario": "mixed", "seat": "p1",
            "seats": ["p1"], "step": 3, "round": 2, "phase": "ACTION",
            "segments": {"setup": "SECRETS"},
        }

    result = GameResult(
        seed=1,
        factions=[],
        windows={
            "keep": entry("good.db", "official"),
            "broken": entry("bad.db", "official"),
            "flow": entry("flow.db", "pax"),
        },
    )

    path = write_window_index(tmp_path, "official", [result])

    official = json.loads(path.read_text(encoding="utf-8"))
    assert set(official["keys"]) == {"keep"}, official
    assert not (tmp_path / "official" / "bad.db").exists()
    pax = json.loads((tmp_path / "pax" / "index.json").read_text(encoding="utf-8"))
    assert set(pax["keys"]) == {"flow"}


def test_stale_window_folder_is_refused_or_cleared(tmp_path: Path) -> None:
    """A stale snapshot folder is an explicit error unless ``--clear-windows`` replaces it."""
    target = tmp_path / "official"
    target.mkdir()
    (target / "stale.db").write_bytes(b"old snapshot")

    with pytest.raises(SystemExit):
        main(["--games", "0", "--dump-windows", str(tmp_path)])

    assert main(["--games", "0", "--dump-windows", str(tmp_path), "--clear-windows"]) == 0
    assert not (target / "stale.db").exists()


def test_invariants_catch_negative_trade_goods(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    assert check_invariants(state) == []

    state.players[pid].trade_goods = -1

    assert check_invariants(state) == [f"{pid}.trade_goods = -1 < 0"]
