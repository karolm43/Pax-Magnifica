"""Route-level coverage gate (audit B2/H9): every actor-bearing POST route is either mapped to a
bot action (``src/api/bot_http.HTTP``) or explicitly exempt with a reason.

The bot only plays what the catalog can express, so a new player-facing route that nobody mapped
would silently stay out of every bot game and out of the fuzzer. A route that is a real bot gap
(not a UI/meta route) is listed as ``GAP`` - the list must shrink, never grow unnoticed.
"""

from __future__ import annotations

import pytest

from src.api.app import create_app
from src.api.bot_http import HTTP
from src.core.event_store import EventStore
from src.core.registry import StaticDataRegistry

_META = "meta / UI route, not a game decision"
_GAP = "GAP: player-facing route the bot catalog does not express yet"
_MANUAL = "GAP: manual variant of an automatic step (the bot uses the catalog route instead)"

EXEMPT: dict[str, str] = {
    # Meta: chat, clock, reaction preferences, boost requests, bug reports, epilogue, undo.
    "/boosts/request": _META,
    "/boosts/settings": _META,
    "/boosts/watch": _META,
    "/boosts/withdraw": _META,
    "/bug-report": _META,
    "/chat/send": _META,
    "/clock/configure": _META,
    "/clock/disable": _META,
    "/clock/pause": _META,
    "/clock/resume": _META,
    "/epilogue/open": _META,
    "/epilogue/vote": _META,
    "/reaction-pause/pass": _META,
    "/reaction-pause/wait": _META,
    "/reaction-settings/auto-pass": _META,
    "/reaction-settings/prefs": _META,
    "/action-card/held/freeze": _META,
    "/action-card/held/unfreeze": _META,
    "/action-card/held/wait": _META,
    "/undo/mine": "Undo is forbidden in bot logic (src/engine/CLAUDE.md)",
    "/turn/next-player": "operator/UI skip; the bot passes or ends its turn",
    "/tactical/undo-move": "Undo is forbidden in bot logic (src/engine/CLAUDE.md)",
    # Manual variants of steps the catalog covers through another route.
    "/tactical/move-batch": _MANUAL,
    "/tactical/invasion/declare": _MANUAL,
    "/tactical/invasion/skip": _MANUAL,
    "/tactical/invasion/custodians/cancel": _MANUAL,
    "/tactical/battle/sustain": _MANUAL,
    "/tactical/fleet-pool/ground-ship-pool": _MANUAL,
    "/tactical/system/{position}/capture": _MANUAL,
    "/strategy/secondary/queue": _MANUAL,
    "/strategy/secondary/unqueue": _MANUAL,
    # Real gaps: components and transactions the bot cannot use yet.
    "/action-card/reveal": _GAP,
    "/capture/return-own": _GAP,
    "/debt/give": _GAP,
    "/debt/return": _GAP,
    "/expeditions/perform": _GAP,
    "/faction-component/play": _GAP,
    "/fracture/ingress": _GAP,
    "/frontier-card/play": _GAP,
    "/hold/play": _GAP,
    "/leader/claim-unlock": _GAP,
    "/promissory/play": _GAP,
    "/relic/forge": _GAP,
    "/relic/play": _GAP,
    "/stations/convert-commodities": _GAP,
    "/tactical/battle/afb/extra-dice": _GAP,
    "/tactical/battle/relic-adjust": _GAP,
    "/tactical/battle/relic-reroll": _GAP,
    "/tactical/component-action": _GAP,
    "/technology/ability": _GAP,
    "/thunders-edge/place": _GAP,
    "/transactions/table/close": _GAP,
    "/transactions/table/open": _GAP,
    "/transactions/table/ready": _GAP,
    "/transactions/table/side": _GAP,
}


@pytest.fixture(scope="module")
def actor_post_routes() -> set[str]:
    app = create_app(registry=StaticDataRegistry(), store=EventStore(":memory:"))
    paths = app.openapi()["paths"]
    return {
        path
        for path, methods in paths.items()
        if "post" in methods
        and any(p["name"] == "X-Actor-Id" for p in methods["post"].get("parameters", []))
    }


def test_every_actor_post_route_is_mapped_or_exempt(actor_post_routes: set[str]) -> None:
    mapped = {path for path, _ in HTTP.values()}
    unclassified = actor_post_routes - mapped - set(EXEMPT)
    assert not unclassified, (
        f"actor-bearing POST routes neither mapped in bot_http.HTTP nor exempt: "
        f"{sorted(unclassified)}"
    )


def test_exempt_list_is_not_stale(actor_post_routes: set[str]) -> None:
    mapped = {path for path, _ in HTTP.values()}
    assert not set(EXEMPT) & mapped, f"mapped now - remove from EXEMPT: {set(EXEMPT) & mapped}"
    assert set(EXEMPT) <= actor_post_routes, sorted(set(EXEMPT) - actor_post_routes)


def test_every_mapped_route_exists(actor_post_routes: set[str]) -> None:
    mapped = {path for path, _ in HTTP.values()}
    # Mapped routes without the actor header (operator-only / actor in the body) are allowed;
    # they must still exist as POST routes.
    app = create_app(registry=StaticDataRegistry(), store=EventStore(":memory:"))
    posts = {p for p, m in app.openapi()["paths"].items() if "post" in m}
    assert mapped <= posts, sorted(mapped - posts)
