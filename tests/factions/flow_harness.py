"""Harness scenariuszy frakcji przez PRAWDZIWE API (RULES.md 62.0, decyzja użytkownika 2026-11-12).

Scenariusz = nowa gra przez ``/game/new`` + setup, sytuacja ułożona God-Mode ``/god-mode/patch``
(jednostki, planety, liderzy, technologie, ręka notek), a potem PRAWDZIWY przebieg przez
endpointy gry (aktywacja, ruch, walka, inwazja, koniec tury, faza statusu). Sprawdzamy to, co widzi
gracz: decyzję w ``/offers``, kartę „Available now” (``/faction-component/available-now``),
zagrywalność notki/akcji i skutek po użyciu.

Każdy scenariusz oznacza ``@covers("<kategoria>:<id>", ...)`` komponenty, których dostępność
sprawdza. ``test_flow_coverage.py`` wymaga scenariusza dla KAŻDEGO interaktywnego komponentu
każdej zaimplementowanej frakcji (oferta, użycie w oknie, ACTION, notka) - także przyszłych.

Coverage is counted per content set (T-0452): an unprefixed key credits the official set, and a
``pax:<kategoria>:<id>`` key credits the PAX set (a scenario that runs ``Flow(..., pax=True)``
must use the prefixed form). The compliance sweep may still credit a PAX component from an
unprefixed key when its PAX text is identical to the official one.

With ``CUSTODIAN_DUMP_WINDOWS=<dir>`` set, every step also leaves a saved game behind the first
time the scenario shows a decision-window key (T-0258): the night-audit screenshot sweep (T-0256)
opens the windows random fuzz games rarely reach. The key and the save format come from the
fuzzer (``tests/engine/fuzz.py``, ``--dump-windows``); see ``tests/window_dump.py``. Unset, the
harness behaves exactly as before.

With ``CUSTODIAN_LAB_DIR=<dir>`` set, the FIRST player-facing helper call of a scenario
(``offers``, ``available``, ``playable``, ``play_note``) also leaves one saved game per
``@covers`` key - the game frozen at the moment the scenario starts looking for that component
(T-0281). ``python -m tests.lab_build`` runs the flow suite with this variable set and indexes
the saves; ``GET /lab`` / ``POST /lab/load`` then open the "card is usable" table in the UI.
Unset, the harness behaves exactly as before.
"""

from __future__ import annotations

import importlib
import json
import os
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.setup_helpers import close_client, enter_client, finish_setup
from tests.window_dump import FlowWindows, current_node, node_digest, node_slug, root_from_env

Json = dict[str, Any]

COVERS_ATTR = "__flow_covers__"

PAX_KEY_PREFIX = "pax:"
"""Prefix of a ``@covers`` key crediting the PAX set (T-0452): ``pax:<category>:<id>``."""

LAB_ENV_VAR = "CUSTODIAN_LAB_DIR"
"""T-0281: set to a directory -> one "ready to play" save per ``@covers`` key of a scenario."""

LAB_META_DIR = "_entries"
"""Sidecars of the lab saves (one per scenario); ``tests.lab_build`` merges them into the index."""

# Fixed setup seed: the map, the speaker, the deck orders and the secret deal are the same on
# every run, so a scenario only depends on what the test sets up itself (T-0029). A test whose
# meaning depends on which card is drawn must still set that card on purpose.
FLOW_SEED = 2026


def covers(*component_keys: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Oznacza scenariusz: sprawdza dostępność tych komponentów w prawdziwym przebiegu.

    A key is ``"<category>:<id>"`` (official set) or ``"pax:<category>:<id>"`` (PAX set, T-0452);
    a scenario running ``Flow(..., pax=True)`` must carry the prefixed form.
    """

    def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
        setattr(fn, COVERS_ATTR, tuple(component_keys))
        return fn

    return decorate


def lab_root_from_env() -> Path | None:
    """Lab directory from :data:`LAB_ENV_VAR`; a relative path is resolved against the repo.

    Only a real directory name enables the lab: empty and ``0`` keep the harness off.
    """
    raw = os.environ.get(LAB_ENV_VAR, "").strip()
    if not raw or raw == "0":
        return None
    path = Path(raw)
    return path if path.is_absolute() else Path(__file__).resolve().parents[2] / path


def lab_tag(node: str) -> str:
    """File-name tag of a scenario: the test tail plus a digest of the full node id."""
    tail = node.partition("::")[2] or node
    return f"{node_slug(tail)}-{node_digest(node)}"


def covered_keys_of(node: str) -> tuple[str, ...]:
    """``@covers`` keys of the test named by the pytest node id (``()`` outside a flow test)."""
    path, _, rest = node.partition("::")
    if not rest or not path.endswith(".py"):
        return ()
    name = rest.split("::")[0].partition("[")[0]
    module = path[:-3].replace("\\", ".").replace("/", ".")
    try:
        loaded = importlib.import_module(module)
    except ImportError:
        return ()
    return tuple(getattr(getattr(loaded, name, None), COVERS_ATTR, ()))


class Flow:
    """Gra 2-osobowa: ``me`` = testowana frakcja, ``other`` = rywal; faza akcji, tura ``me``."""

    def __init__(
        self, registry: StaticDataRegistry, faction: str, other: str = "", third: str = "",
        pax: bool = False,
    ) -> None:
        """``third`` = an optional third faction (``self.third``) for effects that need a combat
        or a deal between two players other than ``me`` (The Cavalry, RULES.md 62.21). ``pax``
        creates the game with the PAX content set (T-0107)."""
        self.registry = registry
        other = other or ("sol" if faction != "sol" else "letnev")
        # Sterowany zegar serwera: okna reakcji trwają stały czas (RULES.md 54.11), więc scenariusz
        # „przeczekuje” je przesunięciem czasu zamiast prawdziwego czekania.
        self.clock = [1_000_000.0]
        # ``CUSTODIAN_DUMP_WINDOWS`` (T-0258): one sink per scenario, off unless a dir is set.
        root = root_from_env()
        self._windows = FlowWindows(root) if root is not None else None
        # ``CUSTODIAN_LAB_DIR`` (T-0281): one "ready to play" save per ``@covers`` key, written
        # the first time the scenario looks at what the player can use (``_lab_snapshot``).
        self._lab = lab_root_from_env()
        self._lab_tag = lab_tag(current_node())
        self._lab_written: set[str] = set()
        self._steps = 0
        # One portal per Flow instead of one per request: ``TestClient`` without ``with`` starts
        # a thread, an event loop and a socket pair on every call, which occasionally deadlocks
        # under xdist (T-0090). The root conftest closes whatever a test leaves open.
        self.app = create_app(
            registry=registry, store=EventStore(":memory:"), now=lambda: self.clock[0]
        )
        self.client = enter_client(self.app)
        self._closed = False
        seats = [{"faction_id": faction}, {"faction_id": other}]
        if third:
            seats.append({"faction_id": third})
        resp = self.client.post(
            "/game/new",
            json={"players": seats, "seed": FLOW_SEED, **({"pax": True} if pax else {})},
        )
        assert resp.status_code == 200, resp.text
        self._steps += 1
        self._snapshot()  # the setup window is open here (step 1)
        finish_setup(self.client)
        self._steps += 1
        self._snapshot()  # after the setup sequence (step 2)
        state = self.state()
        order = state["seating_order"]
        self.me = next(p for p in order if state["players"][p]["faction"] == faction)
        rivals = [p for p in order if p != self.me]
        self.other = next(
            (p for p in rivals if state["players"][p]["faction"] == other), rivals[0]
        )
        self.third = next((p for p in order if p not in (self.me, self.other)), "")
        self.home = str(state["players"][self.me]["home_position"])
        self.other_home = str(state["players"][self.other]["home_position"])

        def to_action(s: Json) -> None:
            # Przy 2 graczach każdy ma 2 karty strategii (faza strategii kompletna).
            for i, pid in enumerate(order):
                s["players"][pid]["strategy_cards"] = [2 * i + 1, 2 * i + 2]

        self.edit(to_action, phase="ACTION", active=self.me)
        resp = self.client.post("/god-mode/patch", json={"rng_seed": 7})  # powtarzalne kości
        assert resp.status_code == 200, resp.text
        self._steps += 1

    def close(self) -> None:
        """Close the single portal the flow has kept open (idempotent)."""
        if getattr(self, "_closed", True):
            return
        self._closed = True
        close_client(self.client)

    def __enter__(self) -> Flow:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # ------------------------------------------------------------------- stan i God-Mode

    def _snapshot(self) -> None:
        """T-0258: saves the game the first time this scenario shows a decision-window key.

        Does nothing (and reads no state) unless ``CUSTODIAN_DUMP_WINDOWS`` named a directory.
        """
        if self._windows is None:
            return
        try:
            self._windows.snapshot(
                GameState.model_validate(self.state()), self.app.state.ctx.registry,
                step=self._steps, app=self.app,
            )
        except Exception as exc:  # noqa: BLE001 - a diagnostic may not kill the scenario it audits
            # The failure goes to ``<dir>/flows/dump_errors.json`` (the merge writes the report),
            # so a scenario stays exactly as green with dumping on as it is with dumping off.
            self._windows.record_error(step=self._steps, error=f"{type(exc).__name__}: {exc}")

    def _lab_snapshot(self, seat: str | None = None) -> None:
        """T-0281: leaves one "ready to play" save per ``@covers`` key not saved yet.

        Called from the player-facing helpers (``offers``, ``available``, ``playable``,
        ``play_note``) - the moment the scenario starts looking for the component. ``seat`` = the
        player who must act now (default ``self.me``). Does nothing (and reads no state) unless
        ``CUSTODIAN_LAB_DIR`` named a directory, so an ordinary flow run is unchanged.
        """
        lab = self._lab
        if lab is None:
            return
        node = current_node()
        keys = [key for key in covered_keys_of(node) if key not in self._lab_written]
        if not keys:
            return
        try:
            from tests.engine.driver import BotTable
            from tests.engine.fuzz import write_window_save

            state = GameState.model_validate(self.state())
            meta = dict(self.app.state.ctx.map_meta())
            lab.mkdir(parents=True, exist_ok=True)
            entries: list[Json] = []
            for key in keys:
                bare = key[len(PAX_KEY_PREFIX) :] if key.startswith(PAX_KEY_PREFIX) else key
                category, _, component = bare.partition(":")
                name = f"{category}__{component}__{self._lab_tag}.db"
                # ``write_window_save`` reads the map off the table only when no ``meta`` is
                # given; a flow owns the app instead of a ``BotTable``, so a minimal holder
                # reuses that path (``_snapshot`` does the same for window snapshots).
                write_window_save(
                    lab / name, state, cast(BotTable, SimpleNamespace(app=self.app)),
                    label=f"lab:{key}", meta=meta,
                )
                entries.append({
                    "key": key, "file": name, "test": node, "seat": seat or self.me,
                    "content": state.decks.content_set, "name": name.removesuffix(".db"),
                })
            folder = lab / LAB_META_DIR
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{self._lab_tag}.json").write_text(
                json.dumps({"entries": entries}, ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001 - a diagnostic may not kill the scenario it audits
            # Not marked as written: the next player-facing helper call retries this scenario.
            print(f"[lab] {type(exc).__name__}: {exc}")
            return
        self._lab_written.update(keys)

    def state(self) -> Json:
        return self.client.get("/state").json()["state"]  # type: ignore[no-any-return]

    def edit(
        self, fn: Callable[[Json], None] | None = None, *, phase: str | None = None,
        active: str | None = None,
    ) -> None:
        """Zmienia ``players``/``systems`` funkcją ``fn`` i zapisuje przez God-Mode patch."""
        state = self.state()
        if fn is not None:
            fn(state)
        body: Json = {"players": state["players"], "systems": state["systems"]}
        if phase is not None:
            body["phase"] = phase
        if active is not None:
            body["active_player_id"] = active
        resp = self.client.post("/god-mode/patch", json=body)
        assert resp.status_code == 200, resp.text
        self._steps += 1
        self._snapshot()

    def player(self, fn: Callable[[Json], None], pid: str | None = None) -> None:
        self.edit(lambda s: fn(s["players"][pid or self.me]))

    def space(self, position: str, pid: str, units: dict[str, int]) -> None:
        def put(s: Json) -> None:
            s["systems"][position]["space_units"][pid] = dict(units)

        self.edit(put)

    def ground(self, position: str, planet: str, pid: str, units: dict[str, int],
               owner: bool = True) -> None:
        def put(s: Json) -> None:
            system = s["systems"][position]
            system["planet_units"].setdefault(planet, {})[pid] = dict(units)
            if owner:
                system["planet_owners"][planet] = pid

        self.edit(put)

    def clear_space(self, position: str) -> None:
        self.edit(lambda s: s["systems"][position].__setitem__("space_units", {}))

    def grid(self) -> HexGrid:
        return grid_from_state(GameState.model_validate(self.state()), self.registry)

    def set_deck(self, deck: str, cards: list[str], key: str | None = None) -> None:
        """God-Mode: replace a deck's stack, so the drawn cards are the ones a test needs.

        ``deck`` = a field of ``state.decks`` (``relic_deck``, ``exploration_deck``, ...); ``key``
        = the inner deck for ``exploration_deck`` (``hazardous``, ...). A scenario whose meaning
        depends on a drawn card names the cards here instead of trusting the seed's shuffle
        (T-0029); ``relic_deck`` also marks the deck seeded, so the draw does not reshuffle it.
        """
        data = self.state()
        decks: Json = data["decks"]
        if key is None:
            decks[deck] = list(cards)
        else:
            decks.setdefault(deck, {})[key] = list(cards)
        if deck == "relic_deck":
            decks["relic_deck_seeded"] = True
        resp = self.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        self._steps += 1
        self._snapshot()

    def plain_pair(self) -> tuple[str, str]:
        """Dwa sąsiednie zwykłe systemy (bez domów i anomalii)."""
        grid = self.grid()
        state = self.state()
        homes = {str(p["home_position"]) for p in state["players"].values()}

        def plain(pos: str) -> bool:
            return pos in state["systems"] and pos not in homes and not grid.anomalies_at(pos)

        return next(
            (a, b) for a in sorted(state["systems"]) if plain(a)
            for b in sorted(grid.neighbors(a)) if plain(b)
        )

    def planets(self, position: str) -> list[str]:
        system_id = self.state()["systems"][position]["system_id"]
        return list(self.registry.systems[system_id].planets)

    # --------------------------------------------------------------------- przebieg gry

    # Ścieżki, które grają W pauzie ochronnej (RULES.md 54.10) - przed nimi nikt nie pasuje.
    _REACTING = ("/action-card/", "/promissory/", "/reaction-pause/", "/hold/", "/god-mode")

    def pass_reactions(self) -> None:
        """Pauza ochronna w kluczowym oknie: nikt nie reaguje, upływa stały czas okna (54.11)."""
        while self.state().get("reaction_pause"):
            self.release_pause()

    def release_pause(self) -> None:
        """Let ONE protective pause elapse (server clock, 54.11) and leave it in the snapshot."""
        pause = self.state()["reaction_pause"]
        assert pause is not None, "no reaction pause to release"
        self._snapshot()  # the pause itself is the decision window
        self.clock[0] += float(pause["seconds"]) + 1
        resp = self.client.post(
            "/reaction-pause/release", json={"actor_id": self.me, "key": pause.get("key")}
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["released"] is True  # T-0449: the clock already passed

    def finish_hold(self) -> None:
        """Okno Sabotage: nikt nie anuluje karty, upływa stały czas okna (54.11)."""
        held = self.state().get("held_play")
        if held:
            self._snapshot()  # the held play is the decision window
            self.clock[0] += float(held["seconds"]) + 1
            # T-0485: send the server window key (``card_hold.hold_key``) like the UI does.
            held_key = f"{held['player_id']}|{held['card_id']}|{held['opened_at']}"
            resp = self.client.post(
                "/action-card/held/release", json={"actor_id": self.me, "key": held_key}
            )
            assert resp.status_code == 200, resp.text
            assert resp.json()["released"] is True

    def post(self, path: str, body: Json | None = None, ok: bool = True) -> Any:
        if not path.startswith(self._REACTING):
            self.pass_reactions()
        resp = self.client.post(path, json=body if body is not None else {})
        if ok:
            assert resp.status_code == 200, f"{path}: {resp.text}"
        self._steps += 1
        self._snapshot()
        return resp

    def transact(
        self, give: Json | None = None, receive: Json | None = None,
        partner: str | None = None, ok: bool = True,
    ) -> Any:
        """Stół transakcji (RULES.md 47.1b): ja kładę ``give``, partner ``receive``, oba Ready.

        ``ok=False``: zwraca odpowiedź na położenie MOJEJ strony (np. 422) i zamyka stół.
        """
        other = partner or self.other
        pair = {"player_id": self.me, "partner_id": other}
        self.post("/transactions/table/open", pair)
        resp = self.post("/transactions/table/side", {**pair, "side": give or {}}, ok=ok)
        if not ok:
            self.post("/transactions/table/close", pair)
            return resp
        back = {"player_id": other, "partner_id": self.me}
        self.post("/transactions/table/side", {**back, "side": receive or {}})
        self.post("/transactions/table/ready", {**pair, "stamp": self._table_stamp()})
        return self.post(
            "/transactions/table/ready", {**back, "stamp": self._table_stamp()}
        )

    def _table_stamp(self) -> int:
        tables = self.state().get("transaction_tables", [])
        assert tables, "no transaction table to read a stamp from"
        return int(tables[0]["stamp"])

    def activate(self, position: str) -> None:
        self.post("/tactical/activate", {"position": position})

    def move(self, source: str, target: str, ships: dict[str, int],
             cargo: list[Json] | None = None) -> None:
        faction = self.state()["players"][self.me]["faction"]
        self.post("/tactical/move", {
            "faction": faction, "fromPosition": source,
            "ships": [{"baseType": bt, "count": n} for bt, n in ships.items()],
            "cargo": cargo or [], "route": [source, target],
        })

    def end_turn(self, pid: str | None = None) -> None:
        self.post("/turn/end", {"player_id": pid or self.me})

    def battle(self) -> Json:
        return self.client.get("/tactical/battle").json()  # type: ignore[no-any-return]

    # ---------------------------------------------------------------- co widzi gracz

    def offers(self, pid: str | None = None) -> list[Json]:
        self._lab_snapshot(pid)  # T-0281: the open offers ARE the "card is usable" moment
        return self.client.get(  # type: ignore[no-any-return]
            "/offers", params={"player_id": pid or self.me}
        ).json()["offers"]

    def offer(self, name: str, pid: str | None = None) -> Json:
        found = [o for o in self.offers(pid) if name in o["name"] or name in o["label"]]
        assert found, f"No offer '{name}' for {pid or self.me}: {self.offers(pid)}"
        return found[0]

    def has_offer(self, name: str, pid: str | None = None) -> bool:
        return any(name in o["name"] or name in o["label"] for o in self.offers(pid))

    def accept(self, name: str, params: Json | None = None, pid: str | None = None) -> None:
        offer = self.offer(name, pid)
        self.post("/offers/accept", {
            "actor_id": pid or self.me, "offer_id": offer["id"], "params": params or {},
        })

    def boosts(self, pid: str | None = None) -> list[Json]:
        """Cooperative effects the player may request now (RULES.md 54.15)."""
        return self.client.get(  # type: ignore[no-any-return]
            "/boosts", params={"player_id": pid or self.me}
        ).json()["available"]

    def has_boost(self, name: str, pid: str | None = None) -> bool:
        return any(name in b["name"] for b in self.boosts(pid))

    def request_boost(self, name: str, pid: str | None = None, trade_goods: int = 0) -> None:
        """The beneficiary asks for a pull agent (54.15) - the owner then gets the offer."""
        found = [b for b in self.boosts(pid) if name in b["name"]]
        assert found, f"No boost '{name}' for {pid or self.me}: {self.boosts(pid)}"
        self.post("/boosts/request", {
            "player_id": pid or self.me, "boost_id": found[0]["id"], "trade_goods": trade_goods,
        })

    def decline_all(self) -> None:
        for pid in (self.me, self.other):
            for offer in self.offers(pid):
                if not offer["mandatory"]:
                    self.post("/offers/decline", {"actor_id": pid, "offer_id": offer["id"]})
        # T-0863: with every offer declined, a HELD end-of-turn window can still be owed its
        # expedition decision - decline it too (End Turn in the held state), so the turn
        # actually hands over, as ``decline_all`` callers expect.
        window = self.state().get("turn_end_window") or {}
        if window.get("held") and window.get("ended_player"):
            self.post("/turn/end", {"player_id": window["ended_player"]})

    def available(self) -> set[str]:
        self._lab_snapshot()  # T-0281: "Available now" is the card becoming usable
        rows = self.client.get("/faction-component/available-now").json()["components"]
        return {f"{r['player_id']}:{r['component_id']}" for r in rows}

    def playable(self, pid: str | None = None) -> dict[str, Json]:
        self._lab_snapshot(pid)  # T-0281: the card a player may play right now
        rows = self.client.get(
            "/faction-component/playable", params={"player_id": pid or self.me}
        ).json()["components"]
        return {r["component_id"]: r for r in rows}

    def use(self, kind: str, component: str, params: Json | None = None,
            pid: str | None = None) -> Any:
        return self.post("/faction-component/play", {
            "player_id": pid or self.me, "kind": kind, "component_id": component,
            "params": params or {},
        })

    def notes_playable(self, pid: str) -> dict[str, Json]:
        rows = self.client.get("/promissory/playable", params={"player_id": pid}).json()["notes"]
        return {r["note_id"]: r for r in rows}

    def play_note(self, pid: str, note: str, params: Json | None = None) -> Any:
        self._lab_snapshot(pid)  # T-0281: the note is in ``pid``'s hand and legal to play now
        return self.post("/promissory/play", {
            "player_id": pid, "note_id": note, "params": params or {},
        })

    def give_note(self, template: str, to: str) -> str:
        """Notkę frakcji ``me`` (szablon) dostaje gracz ``to`` do ręki; zwraca id karty."""
        def put(s: Json) -> None:
            mine = s["players"][self.me]["private"]["promissory_notes"]
            if template in mine:
                mine.remove(template)
            s["players"][to]["private"]["promissory_notes"].append(template)

        self.edit(put)
        return template

    # ------------------------------------------------------------------ kroki i walka

    def to_step(self, step: str) -> None:
        """``/tactical/step/next`` aż do kroku ``step`` (pomija puste kroki jak UI)."""
        for _ in range(8):
            if self.state()["tactical_step"] == step:
                return
            self.post("/tactical/step/next")
        raise AssertionError(f"Did not reach step {step}: {self.state()['tactical_step']}")

    def assign_auto(self) -> None:
        """Każda strona pokrywa wymagane trafienia: Sustain Damage, potem nieuszkodzone, potem
        uszkodzone jednostki (``required`` jest kluczowane frakcją, jak w UI)."""
        view = self.battle()
        for faction, need in (view.get("required") or {}).items():
            if int(need) <= 0 or faction != view.get("assigning"):
                continue  # straty przypisuje strona, której teraz kolej (jak w UI)
            side = view["attacker"] if view["attacker"]["faction"] == faction else view["defender"]
            left = int(need)
            sustain: list[Json] = []
            destroy: list[Json] = []
            damaged: list[Json] = []
            fresh_left: dict[str, int] = {}
            for unit in side["units"]:
                take = min(left, int(unit.get("sustainable") or 0))
                if take:
                    sustain.append({"baseType": unit["baseType"], "count": take})
                    left -= take
                fresh_left[unit["baseType"]] = (
                    int(unit["count"]) - int(unit.get("damaged") or 0) - take
                )
            for unit in side["units"]:
                take = min(left, fresh_left[unit["baseType"]])
                if take:
                    destroy.append({"baseType": unit["baseType"], "count": take})
                    left -= take
            for unit in side["units"]:
                take = min(left, int(unit.get("damaged") or 0))
                if take:
                    damaged.append({"baseType": unit["baseType"], "count": take})
                    left -= take
            self.post("/tactical/battle/assign", {
                "faction": faction, "sustain": sustain, "destroy": destroy,
                "destroyDamaged": damaged,
            })

    def resolve_fleet_pool(self) -> bool:
        """Okno puli floty (RULES.md 42.1 - także w trakcie walki): usuń podpowiedź silnika."""
        window = self.state().get("pending_window") or {}
        if window.get("window_type") != "FLEET_POOL":
            return False
        view = self.client.get("/tactical/fleet-pool").json()
        self.post("/tactical/fleet-pool/resolve", {
            "faction": view["player"],
            "remove": [{"baseType": bt, "count": n} for bt, n in view["suggestion"].items()],
        })
        return True

    def fight(self, stop: Callable[[], bool] | None = None, rounds: int = 12) -> None:
        """Prowadzi walkę (AFB, rzuty, straty) aż ``stop()`` albo koniec walki."""
        for _ in range(rounds * 4):
            if stop is not None and stop():
                return
            if self.resolve_fleet_pool():
                continue
            view = self.battle()
            step = view.get("step")
            if not view.get("active") or step in (None, "DONE"):
                return
            if step == "AFB":
                self.post("/tactical/battle/afb")
            elif step == "ROLL":
                self.post("/tactical/battle/roll")
            elif step == "ASSIGN":
                self.assign_auto()
            elif step == "TRIGGERS":
                self.decline_all()
            elif step == "ANNOUNCE":
                self.post("/tactical/battle/announce-retreat",
                          {"faction": self.me, "announce": False}, ok=False)
                self.post("/tactical/battle/announce-retreat",
                          {"faction": self.other, "announce": False}, ok=False)
            else:
                raise AssertionError(f"Unexpected combat step {step}")
        raise AssertionError("Combat did not finish.")

    # ------------------------------------------------------------ gotowe sytuacje

    def invade_own_home(self, attackers: int = 2, defenders: int = 1) -> str:
        """Przeciwnik trzyma jedną planetę domu ``me``; ``me`` ma piechotę na drugiej planecie i
        ``attackers`` piechoty na transportowcu. Aktywacja domu → INVASION. Zwraca planetę celu."""
        target, source = self.planets(self.home)[0], self.planets(self.home)[1]

        def setup(s: Json) -> None:
            system = s["systems"][self.home]
            system["planet_units"] = {
                source: {self.me: {"infantry": 3}},
                target: {self.other: {"infantry": defenders}},
            }
            system["planet_owners"] = {source: self.me, target: self.other}
            system["space_units"] = {self.me: {"carrier": 1, "infantry": attackers}}

        self.edit(setup)
        self.activate(self.home)
        self.to_step("INVASION")
        if self.state()["invasion"] is None:
            self.post("/tactical/invasion/begin")
        return target

    def ground_combat(self, attackers: int = 2, defenders: int = 1) -> str:
        """Inwazja na własny dom aż do startu walki naziemnej. Zwraca planetę walki."""
        target = self.invade_own_home(attackers, defenders)
        self.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "infantry", "count": attackers},
        ]})
        for _ in range(4):
            if self.state()["invasion"]["phase"] == "GROUND_COMBAT":
                break
            self.post("/tactical/invasion/next")
        self.post("/tactical/battle/start", {"planet": target})
        return target

    def space_combat(self, mine: dict[str, int], theirs: dict[str, int]) -> str:
        """Obie floty w zwykłym systemie, aktywacja, krok SPACE_COMBAT i start walki."""
        position, _ = self.plain_pair()
        self.space(position, self.me, mine)
        self.space(position, self.other, theirs)
        self.activate(position)
        self.to_step("SPACE_COMBAT")
        self.start_space_combat()
        return position

    def start_space_combat(self) -> None:
        """Entering SPACE_COMBAT starts the combat (RULES.md 19.1); by hand only if it did not."""
        if self.state()["active_combat"] is None:
            self.post("/tactical/battle/start", {})

    def pass_and_end(self, pid: str) -> None:
        """Gracz ``pid`` (aktywny) pasuje i kończy turę - następny zaczyna swoją.

        Pas wymaga zagranej karty strategii, więc God-Mode oznacza ją jako wyczerpaną.
        T-0863: the pass may AUTO-OPEN the held end-of-turn window. Decline its offers and
        finish the hand-over (End Turn declines the expedition when only that is owed) - or
        fail loudly; the caller expects the next player's turn to begin.
        """
        def played(p: Json) -> None:
            p["exhausted_strategy_cards"] = list(p["strategy_cards"])

        self.player(played, pid)
        self.post("/turn/pass", {"player_id": pid})
        self.pass_reactions()
        window = self.state().get("turn_end_window") or {}
        if not (window.get("held") and window.get("ended_player") == pid):
            resp = self.client.post("/turn/end", json={"player_id": pid})
            assert resp.status_code == 200, f"/turn/end: {resp.text}"
            self._steps += 1
            self._snapshot()
            window = self.state().get("turn_end_window") or {}
            assert not (window.get("held") and window.get("ended_player") == pid), (
                f"pass_and_end([{pid}]): turn stayed held after /turn/end: {window}"
            )
            return
        for _ in range(64):
            window = self.state().get("turn_end_window") or {}
            if not (window.get("held") and window.get("ended_player") == pid):
                return
            declined = False
            for seat in self.state()["seating_order"]:
                offers = [o for o in self.offers(seat) if not o["mandatory"]]
                if not offers:
                    continue
                resp = self.client.post(
                    "/offers/decline", json={"actor_id": seat, "offer_id": offers[0]["id"]}
                )
                if resp.status_code == 200:
                    self._steps += 1
                    self._snapshot()
                    declined = True
                    break
            if declined:
                continue
            resp = self.client.post("/turn/end", json={"player_id": pid})
            assert resp.status_code == 200, (
                f"pass_and_end([{pid}]): held window did not hand over: {resp.text}"
            )
            self._steps += 1
            self._snapshot()
            window = self.state().get("turn_end_window") or {}
            assert not (window.get("held") and window.get("ended_player") == pid), (
                f"pass_and_end([{pid}]): turn is still held after the decline: {window}"
            )
            return
        raise AssertionError(f"pass_and_end([{pid}]): held end-of-turn window never closed")

    def other_turn(self) -> None:
        """Tura przechodzi na rywala: ``me`` robi akcję taktyczną (aktywacja zwykłego systemu)
        i kończy turę BEZ pasu, więc po pasie rywala znów zaczyna się tura ``me``."""
        position, _ = self.plain_pair()
        self.activate(position)
        self.end_turn()

    def set_tile(self, position: str, system_id: str) -> None:
        """God-Mode: inny kafel na pozycji (rzadka mapa startowa nie ma planet poza domami)."""
        def put(s: Json) -> None:
            s["systems"][position]["system_id"] = system_id

        self.edit(put)

    def neighbor_of(self, position: str) -> str:
        """Sąsiad pozycji na planszy (do podmiany kafla - anomalia znika razem z kaflem)."""
        homes = {str(p["home_position"]) for p in self.state()["players"].values()}
        return next(p for p in sorted(self.grid().neighbors(position))
                    if p in self.state()["systems"] and p not in homes)

    def to_status(self) -> None:
        """Koniec fazy akcji (God-Mode ``/phase/skip``) - wejście w fazę statusu."""
        self.post("/phase/skip")
        assert self.state()["phase"] == "STATUS"

    def finish_scoring(self) -> None:
        """Everybody is done with step 1, the speaker reveals the next objective (step 2)."""
        for pid in self.state()["seating_order"]:
            self.post("/status/finish-scoring", {"player_id": pid}, ok=False)
        if (self.state().get("status") or {}).get("step") == "REVEAL_OBJECTIVE":
            self.post("/status/reveal", {"player_id": self.state()["speaker_id"]})

    def finish_status(self, *, stop_at: str | None = None) -> None:
        """Prawdziwe kroki statusu: koniec punktacji, rozdział żetonów (cała pula na taktyczne).

        T-0276: the last redistribute ends the status phase by itself (the speaker no longer
        clicks "Next phase"), so the windows "at the end of the status phase" open in that final
        settle. T-0307: that settle also opens the protective pause of the strategy-card return
        (and the next phase's start pause). Finishing the status phase means everybody is done
        with those windows, so they elapse here - pass ``stop_at`` to leave ONE of them open for
        the scenario, as ``"<event>/<moment>"`` (``"strategy.cards_returned/when"`` = Political
        Stability's window, ``"phase/start"`` = the start of the next phase, e.g. Ancient Burial
        Sites). Pauses of other windows are released first, so the scenario sees exactly the
        window it plays in; a ``stop_at`` that never opens is an assertion failure.

        Raises:
            AssertionError: The pause named by ``stop_at`` never opened.
        """
        if (self.state().get("status") or {}).get("step") != "REDISTRIBUTE":
            self.finish_scoring()
        state = self.state()
        unassigned = (state.get("status") or {}).get("unassigned_cc", {})
        for pid in state["seating_order"]:
            p = state["players"][pid]
            self.post("/status/redistribute", {
                "player_id": pid,
                "tactical": p["tactical_cc"] + int(unassigned.get(pid, 0)),
                "fleet": p["fleet_cc"], "strategic": p["strategic_cc"],
            })
        if stop_at is None:
            self.pass_reactions()
            return
        for _ in range(2 * len(state["seating_order"]) + 2):  # one return window per holder + 1
            pause = self.state().get("reaction_pause")
            if pause is None:
                raise AssertionError(f"no pause of {stop_at!r} after the status phase")
            if f"{pause['event']}/{pause['moment']}" == stop_at:
                return
            self.release_pause()
        raise AssertionError(f"did not reach the pause of {stop_at!r}")
