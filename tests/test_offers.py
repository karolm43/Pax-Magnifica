"""Testy decyzji graczy: oferty technologii (RULES.md 56) - silnik nigdy nie wybiera za gracza."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import battle, cooperative, damage, offers, relics, rules_hooks, triggers
from src.core.activity import derive_activity
from src.core.components import ComponentCategory
from src.core.event_store import EventStore
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    CombatStep,
    GameState,
    PendingOffer,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookSource
from tests.test_battle import _grid as battle_grid
from tests.test_battle import _state as battle_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _tech(state: GameState, player_id: str, *techs: str) -> GameState:
    state.players[player_id].technologies = list(techs)
    return state


def _only_offer(state: GameState) -> PendingOffer:
    assert len(state.pending_offers) == 1
    return state.pending_offers[0]


# --- Duranium Armor: wybór naprawianej jednostki ------------------------------------------


def _da_state() -> GameState:
    state = _tech(
        battle_state({"p1": {"dreadnought": 1, "cruiser": 1}, "p2": {"cruiser": 1}}), "p1", "da"
    )
    system = state.systems["000"]
    damage.set_damaged(system, "space", "p1", "dreadnought", 1)
    damage.set_damaged(system, "space", "p1", "cruiser", 1)
    return state


def _round_end(state: GameState) -> None:
    triggers.fire(
        state, GameEvent.COMBAT_ROUND, Moment.END,
        ctx={"kind": "space", "round": 1, "position": "000", "planet": "",
             "attacker": "p1", "defender": "p2", "phase": "combat", "sustained": {}},
    )


def test_duranium_armor_przy_dwoch_typach_pyta_gracza_i_niczego_nie_naprawia_sam() -> None:
    state = _da_state()
    _round_end(state)
    offer = _only_offer(state)
    assert offer.mandatory and offer.player_id == "p1"
    system = state.systems["000"]
    assert damage.damaged_count(system, "space", "p1", "dreadnought") == 1
    assert damage.damaged_count(system, "space", "p1", "cruiser") == 1
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.REACTION


def test_duranium_armor_odpowiedz_gracza_naprawia_wybrana_jednostke(
    registry: StaticDataRegistry,
) -> None:
    state = _da_state()
    _round_end(state)
    offer = _only_offer(state)
    view = offers.offer_view(state, registry, offer)
    assert view["name"] == "Duranium Armor" and view["mandatory"]
    values = {o["value"] for o in view["inputs"][0]["options"]}
    assert values == {"dreadnought", "cruiser"}
    done = triggers.accept_offer(state, "p1", offer.id, {"unit": "cruiser"})
    system = done.systems["000"]
    assert damage.damaged_count(system, "space", "p1", "cruiser") == 0  # wybór gracza
    assert damage.damaged_count(system, "space", "p1", "dreadnought") == 1
    assert done.pending_offers == [] and done.pending_window is None


def test_decyzji_obowiazkowej_nie_mozna_odrzucic_a_zly_wybor_jest_odrzucany() -> None:
    state = _da_state()
    _round_end(state)
    offer = _only_offer(state)
    with pytest.raises(ValueError, match="mandatory"):
        triggers.decline_offer(state, "p1", offer.id)
    with pytest.raises(ValueError, match="valid option"):
        triggers.accept_offer(state, "p1", offer.id, {"unit": "carrier"})
    with pytest.raises(ValueError, match="valid option"):
        triggers.accept_offer(state, "p1", offer.id, {})
    with pytest.raises(ValueError, match="belongs to p1"):
        triggers.accept_offer(state, "p2", offer.id, {"unit": "cruiser"})


def test_duranium_armor_przy_jednym_typie_nie_ma_czego_decydowac() -> None:
    state = _tech(battle_state({"p1": {"dreadnought": 2}, "p2": {"cruiser": 1}}), "p1", "da")
    damage.set_damaged(state.systems["000"], "space", "p1", "dreadnought", 2)
    _round_end(state)
    assert state.pending_offers == []
    assert damage.damaged_count(state.systems["000"], "space", "p1", "dreadnought") == 1


# --- Assault Cannon: decyduje OFIARA, walka czeka -------------------------------------------


def _ac_state() -> GameState:
    return _tech(
        battle_state({"p1": {"cruiser": 3}, "p2": {"cruiser": 1, "destroyer": 1, "fighter": 2}}),
        "p1",
        "asc",
    )


def test_assault_cannon_pyta_ofiare_a_walka_czeka_w_kroku_triggers(
    registry: StaticDataRegistry,
) -> None:
    started = battle.start_combat(_ac_state(), battle_grid(), registry)
    combat = started.active_combat
    assert combat is not None and combat.step is CombatStep.TRIGGERS
    offer = _only_offer(started)
    assert offer.player_id == "p2" and offer.owner_id == "p1" and offer.mandatory
    # nic nie zginęło, dopóki ofiara nie zdecyduje
    assert started.systems["000"].space_units["p2"] == {
        "cruiser": 1, "destroyer": 1, "fighter": 2,
    }
    with pytest.raises(ValueError, match="not the current combat step"):
        battle.roll_round(started, battle_grid(), registry)


def test_assault_cannon_ofiara_wybiera_a_walka_rusza_dalej(registry: StaticDataRegistry) -> None:
    started = battle.start_combat(_ac_state(), battle_grid(), registry)
    offer = _only_offer(started)
    view = offers.offer_view(started, registry, offer)
    assert {o["value"] for o in view["inputs"][0]["options"]} == {"cruiser", "destroyer"}
    with pytest.raises(ValueError, match="belongs to p2"):
        offers.accept(started, battle_grid(), registry, "p1", offer.id, {"ship": "cruiser"})
    done = offers.accept(started, battle_grid(), registry, "p2", offer.id, {"ship": "cruiser"})
    assert done.systems["000"].space_units["p2"] == {"destroyer": 1, "fighter": 2}
    assert done.active_combat is not None
    assert done.active_combat.step is CombatStep.AFB  # destroyer ma AFB; walka ruszyła dalej
    assert done.pending_window is None
    # Opcje z grafiką jednostki (sprite w kafelku), a okno bitwy dostaje efekt do animacji.
    assert {o["meta"]["unit"] for o in view["inputs"][0]["options"]} == {"cruiser", "destroyer"}
    assert done.active_combat.effects == [
        {"kind": "assault_cannon", "player": "p1", "victim": "p2", "unit": "cruiser"}
    ]


def test_assault_cannon_ofiara_z_jednym_typem_nie_ma_wyboru(registry: StaticDataRegistry) -> None:
    state = _tech(
        battle_state({"p1": {"cruiser": 3}, "p2": {"cruiser": 2, "fighter": 1}}), "p1", "asc"
    )
    started = battle.start_combat(state, battle_grid(), registry)
    assert started.pending_offers == []
    assert started.systems["000"].space_units["p2"] == {"cruiser": 1, "fighter": 1}


def test_assault_cannon_offer_leaves_exactly_one_use_note(
    registry: StaticDataRegistry,
) -> None:
    """T-0926: accepting the combat-start offer writes one ``ability_used`` note (the owner's
    Assault Cannon), not a second one for the victim who answered the offer."""
    started = battle.start_combat(_ac_state(), battle_grid(), registry)
    offer = _only_offer(started)
    done = offers.accept(started, battle_grid(), registry, "p2", offer.id, {"ship": "cruiser"})
    entry = derive_activity(f"offer:accept:{offer.id}", started, done)
    assert entry is not None
    used = [(f.player_id, f.value) for f in entry.facts if f.type == "ability_used"]
    assert used == [("p1", "technologies:asc")]


def test_a_lapsed_mandatory_offer_gets_no_use_note(registry: StaticDataRegistry) -> None:
    """T-0926: the lapse note of a mandatory offer whose condition no longer holds is the only
    fact - no ``ability_used`` note is added on top of it."""
    state = battle_state({"p1": {"cruiser": 1}})
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, HookSource(rules_hooks.SOURCE_AGENDA, "test_lapse"),
            decide=True, condition=lambda _s, _p, _c: False, label="Lapse test",
            inputs=lambda _s, _r, _p, _c: [{
                "key": "x", "kind": "choice", "label": "X", "always": True,
                "options": [{"id": "a", "value": "a", "label": "A"}],
            }],
        )(lambda *_a: None)
        hook = next(h for h in rules_hooks.all_hooks() if h.label == "Lapse test")
        offer = PendingOffer(
            id="of-lapse", player_id="p1", event="turn", moment="end",
            hook_seq=hook.seq, hook_id=hook.hook_id or None, label="Lapse test",
            ctx={}, mandatory=True,
        )
        state.pending_offers = [offer]
        done = offers.accept(state, battle_grid(), registry, "p1", offer.id, {})
    entry = derive_activity(f"offer:accept:{offer.id}", state, done)
    assert entry is not None
    facts = [(f.type, f.value) for f in entry.facts if f.type in ("offer_lapsed", "ability_used")]
    assert facts == [("offer_lapsed", "agendas:test_lapse")]


# --- T-0926: the note a waiting follow-up owes is settled once, when its offer is gone --------

_OWING = "relics:test_owing"
_FOLLOW_UP = (GameEvent.FACTION_ABILITY_USED, Moment.AFTER)


@pytest.fixture
def follow_up_hooks(registry: StaticDataRegistry) -> Iterator[None]:
    """p1's relic asks an optional rest of its effect; p2 may answer the same moment."""
    rules_hooks.bind_registry(registry)
    relic = HookSource(rules_hooks.SOURCE_RELIC, "test_owing")
    other = HookSource(rules_hooks.SOURCE_RELIC, "test_other")

    def ask(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
        state.players[pid].trade_goods += int(ctx["gain"])
        triggers.fire(state, *_FOLLOW_UP, subject=pid, ctx={"ability": f"{_OWING}:rest"})

    def gain(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
        state.players[pid].trade_goods += 1

    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.START, relic, covers=_OWING)(ask)
        for source, covers in ((relic, _OWING), (other, "relics:test_other")):
            rules_hooks.on_event(
                *_FOLLOW_UP, source, where={"ability": f"{_OWING}:rest"}, optional=True,
                covers=covers, label=covers,
            )(gain)
        yield


def _owing_state(*, gain: int) -> GameState:
    """The relic asked its follow-up; ``gain`` = trade goods its first step really gave."""
    state = battle_state({"p1": {"cruiser": 1}})
    state.active_player_id = "p1"
    state.players["p1"].relics, state.players["p2"].relics = ["test_owing"], ["test_other"]
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"gain": gain})
    assert [o.player_id for o in state.pending_offers] == ["p1", "p2"]
    assert _owing_notes(state) == 0  # the rest waits
    return state


def _owing_notes(state: GameState) -> int:
    return sum(n["component"] == _OWING for n in state.ability_notes)


def _offer_of(state: GameState, player_id: str) -> str:
    (offer,) = triggers.offers_for(state, player_id)
    return offer.id


@pytest.mark.usefixtures("follow_up_hooks")
@pytest.mark.parametrize("gain", [0, 1])
def test_a_declined_follow_up_that_comes_back_leaves_one_note(gain: int) -> None:
    state = _owing_state(gain=gain)
    state = triggers.decline_offer(state, "p1", _offer_of(state, "p1"))
    assert _owing_notes(state) == 0  # it may still come back
    state = triggers.accept_offer(state, "p2", _offer_of(state, "p2"))
    state = triggers.accept_offer(state, "p1", _offer_of(state, "p1"))
    assert _owing_notes(state) == 1
    assert state.pending_window is None and not state.declined_offers


@pytest.mark.usefixtures("follow_up_hooks")
@pytest.mark.parametrize("gain", [0, 1])
def test_a_declined_follow_up_is_noted_at_the_end_only_after_a_real_step(gain: int) -> None:
    state = _owing_state(gain=gain)
    state = triggers.decline_offer(state, "p1", _offer_of(state, "p1"))
    assert _owing_notes(state) == 0
    state = triggers.decline_offer(state, "p2", _offer_of(state, "p2"))
    assert state.pending_window is None and not state.declined_offers
    assert _owing_notes(state) == gain


def _restore_without_the_relic(state: GameState) -> None:
    parked = triggers.offers_for(state, "p1")
    triggers.park_offers(state, parked)
    assert _owing_notes(state) == 0  # parked, not gone
    state.players["p1"].relics = []
    triggers.restore_offers(state, parked, *_FOLLOW_UP)


@pytest.mark.usefixtures("follow_up_hooks")
@pytest.mark.parametrize("gain", [0, 1])
@pytest.mark.parametrize("declined", [False, True])
@pytest.mark.parametrize("remove", [
    lambda s: relics.purge_relic(s, "p1", "test_owing"),
    lambda s: triggers.drop_player_offers(s, "p1"),
    lambda s: triggers.drop_offers(s, *_FOLLOW_UP),
    triggers.drop_all_offers,
], ids=["purge", "elimination", "window", "all"])
def test_a_removed_follow_up_settles_the_note_it_owes(
    remove: Callable[[GameState], None], declined: bool, gain: int
) -> None:
    """Also when it was already declined and only waited to come back (a purge leaves a declined
    offer in its list until the window ends, so its note comes then)."""
    state = _owing_state(gain=gain)
    if declined:
        state = triggers.decline_offer(state, "p1", _offer_of(state, "p1"))
    remove(state)
    assert not triggers.offers_for(state, "p1")
    waits = any(o.player_id == "p1" for o in state.declined_offers)
    assert _owing_notes(state) == (0 if waits else gain)
    for offer in list(state.pending_offers):  # the window ends: nothing is told twice
        state = triggers.decline_offer(state, offer.player_id, offer.id)
    assert _owing_notes(state) == gain


@pytest.mark.usefixtures("follow_up_hooks")
@pytest.mark.parametrize("gain", [0, 1])
def test_a_follow_up_that_cannot_be_offered_again_settles_its_note(gain: int) -> None:
    state = _owing_state(gain=gain)
    _restore_without_the_relic(state)
    assert _owing_notes(state) == gain


_COMPONENT_KEY = re.compile(r"^[a-z_]+:[a-z0-9_-]+$")
_KNOWN_CATEGORIES = {category.value for category in ComponentCategory}


def _assert_component_key(value: str) -> None:
    category, _, _ident = value.partition(":")
    assert category in _KNOWN_CATEGORIES and _COMPONENT_KEY.match(value), value


def test_offer_and_deal_components_are_component_keys(registry: StaticDataRegistry) -> None:
    """T-0926 guard: every component an offer, deal or faction follow-up can take for its
    note is a known component key (``category:id``), never the offer's sentence label."""
    seen = 0
    for hook in rules_hooks.all_hooks():
        if not hook.decide:
            continue
        offer = PendingOffer(
            id="guard", player_id="p1", event="guard", moment="when",
            hook_seq=hook.seq, hook_id=hook.hook_id or None,
            label=hook.label, ctx={},
        )
        key = triggers.offer_component(offer)
        if key is not None:
            _assert_component_key(key)
            seen += 1
        if hook.covers and cooperative.is_pull(hook.covers):
            _assert_component_key(hook.covers)
    for source in cooperative._PULL_COMPONENTS:
        offer = PendingOffer(
            id="guard-deal", player_id="p1", event="guard", moment="when",
            hook_seq=cooperative.COMPONENT_HOOK, hook_id=None, label="guard",
            ctx={cooperative.DEAL: {
                "source": source, "owner": "p2", "requester": "p1",
            }},
        )
        assert triggers.offer_component(offer) == source
        _assert_component_key(source)
        seen += 1
    assert seen > 100


# --- Magen Defense Grid: cel wybiera właściciel ------------------------------------------------


def test_magen_pyta_wlasciciela_w_ktora_sile_trafic(registry: StaticDataRegistry) -> None:
    state = battle_state(
        planet={"p1": {"infantry": 2, "mech": 1}, "p2": {"infantry": 2, "pds": 1}}
    )
    state.tactical_step = TacticalStep.INVASION
    _tech(state, "p2", "md")
    started = battle.start_combat(state, battle_grid(), registry, "pl")
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.TRIGGERS
    offer = _only_offer(started)
    assert offer.player_id == "p2" and offer.owner_id is None
    done = offers.accept(started, battle_grid(), registry, "p2", offer.id, {"target": "infantry"})
    # C_technology: cel wskazał właściciel; obrońca przypisuje trafienie w kroku startu walki.
    assert done.active_combat is not None and done.active_combat.step is CombatStep.ASSIGN
    assert done.active_combat.hit_targets["p1"]["types"] == ["infantry"]
    done = battle.assign_combat_hits(
        done, battle_grid(), registry, "p1",
        sustain={}, destroy={"infantry": 1}, destroy_damaged={},
    )
    assert done.systems["000"].planet_units["pl"]["p1"] == {"infantry": 1, "mech": 1}
    assert done.active_combat is not None and done.active_combat.step is CombatStep.ROLL


# --- Infantry II: wybór planety w domu --------------------------------------------------------


def _inf_state(planets: list[str]) -> GameState:
    home = SystemState(position="000", system_id="18", planet_owners={p: "p1" for p in planets})
    player = PlayerState(
        player_id="p1", color="red", technologies=["inf2"], home_position="000",
        infantry_ii_on_card=2,
    )
    return GameState(
        phase=Phase.ACTION, active_player_id="p2", seating_order=["p1", "p2"],
        players={"p1": player, "p2": PlayerState(player_id="p2", color="blue")},
        systems={"000": home},
    )


def test_infantry_ii_z_dwiema_planetami_pyta_gracza() -> None:
    state = _inf_state(["a", "b"])
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    offer = _only_offer(state)
    assert state.players["p1"].infantry_ii_on_card == 2  # nic nie stało się samo
    done = triggers.accept_offer(state, "p1", offer.id, {"planet_1": "b", "planet_2": "b"})
    assert done.systems["000"].planet_units["b"]["p1"] == {"infantry": 2}
    assert done.players["p1"].infantry_ii_on_card == 0


def test_infantry_ii_kazda_sztuka_na_wybrana_planete() -> None:
    """„Place each unit … on a planet you control” - sztuki można rozdzielić między planety."""
    state = _inf_state(["a", "b"])
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    offer = _only_offer(state)
    done = triggers.accept_offer(state, "p1", offer.id, {"planet_1": "a", "planet_2": "b"})
    assert done.systems["000"].planet_units["a"]["p1"] == {"infantry": 1}
    assert done.systems["000"].planet_units["b"]["p1"] == {"infantry": 1}


def test_infantry_ii_z_jedna_planeta_nie_ma_wyboru() -> None:
    state = _inf_state(["a"])
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    assert state.pending_offers == []
    assert state.systems["000"].planet_units["a"]["p1"] == {"infantry": 2}


# --- Dacxive Animators / Bio-Stims: oferty "may" ----------------------------------------------


def _won_ctx() -> dict[str, object]:
    return {"kind": "ground", "position": "000", "planet": "pl", "winner": "p1",
            "attacker": "p1", "defender": "p2"}


def test_dacxive_animators_to_oferta_ktora_mozna_przyjac_albo_odrzucic() -> None:
    state = _tech(battle_state(planet={"p1": {"infantry": 1}}), "p1", "dxa")
    triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1", ctx=_won_ctx())
    offer = _only_offer(state)
    assert not offer.mandatory
    assert state.systems["000"].planet_units["pl"]["p1"] == {"infantry": 1}  # nie automatycznie
    accepted = triggers.accept_offer(state, "p1", offer.id, {})
    assert accepted.systems["000"].planet_units["pl"]["p1"] == {"infantry": 2}
    declined = triggers.decline_offer(state, "p1", offer.id)
    assert declined.systems["000"].planet_units["pl"]["p1"] == {"infantry": 1}
    assert declined.pending_offers == []


def test_dacxive_nie_oferuje_przegranemu_ani_po_walce_kosmicznej() -> None:
    state = _tech(battle_state(planet={"p1": {"infantry": 1}}), "p1", "dxa")
    lost = {**_won_ctx(), "winner": "p2"}
    triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p2", ctx=lost)
    space = {**_won_ctx(), "kind": "space"}
    triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1", ctx=space)
    assert state.pending_offers == []


def test_bio_stims_oferuje_odswiezenie_wyczerpanej_technologii(
    registry: StaticDataRegistry,
) -> None:
    state = _tech(battle_state(), "p1", "bs", "pi")
    state.players["p1"].exhausted_technologies = ["pi"]
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    offer = _only_offer(state)
    view = offers.offer_view(state, registry, offer)
    assert [o["value"] for o in view["inputs"][0]["options"]] == ["tech:pi"]
    done = triggers.accept_offer(state, "p1", offer.id, {"target": "tech:pi"})
    assert done.players["p1"].exhausted_technologies == ["bs"]  # karta wyczerpana, pi odświeżona


def test_bio_stims_nie_oferuje_bez_celu_ani_gdy_wyczerpana() -> None:
    state = _tech(battle_state(), "p1", "bs")
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert state.pending_offers == []  # nie ma co odświeżać
    state.players["p1"].technologies = ["bs", "pi"]
    state.players["p1"].exhausted_technologies = ["bs", "pi"]
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert state.pending_offers == []  # Bio-Stims sama jest wyczerpana


# --- Taktyka: oferty blokują wyjście z kroku ----------------------------------------------------


def test_nierozstrzygniete_decyzje_blokuja_zakonczenie_akcji(registry: StaticDataRegistry) -> None:
    from src.core import tactical

    state = _da_state()
    state.tactical_step = TacticalStep.INVASION
    _round_end(state)
    with pytest.raises(ValueError, match="decisions to make"):
        tactical.end_action(state, registry)


# --- API ---------------------------------------------------------------------------------------


def test_api_lista_i_odpowiedz_na_oferte(registry: StaticDataRegistry) -> None:
    state = _da_state()
    _round_end(state)
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = TestClient(app)
    listed = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
    assert len(listed) == 1 and listed[0]["mandatory"] and listed[0]["name"] == "Duranium Armor"
    assert client.get("/offers", params={"player_id": "p2"}).json()["offers"] == []
    bad = client.post(
        "/offers/accept", json={"actor_id": "p1", "offer_id": listed[0]["id"], "params": {}}
    )
    assert bad.status_code == 422
    refuse = client.post(
        "/offers/decline", json={"actor_id": "p1", "offer_id": listed[0]["id"]}
    )
    assert refuse.status_code == 422 and "mandatory" in refuse.json()["detail"]
    ok = client.post(
        "/offers/accept",
        json={"actor_id": "p1", "offer_id": listed[0]["id"], "params": {"unit": "cruiser"}},
    )
    assert ok.status_code == 200
    assert client.get("/offers").json()["offers"] == []
