"""Notatki o zdolnościach działających AUTOMATYCZNIE (RULES.md 62.3, decyzja użytkownika).

Zdolność „you may”, która zawsze się opłaca (Analytical, Brilliant), silnik stosuje sam - ale gracz
ma to zobaczyć. Notatka trafia do feedu Activity jako fakt ``ability_used`` (``core/activity.py``),
a powiadomienie pokazuje się także samemu graczowi. Lista ograniczona do ostatnich wpisów.

``position`` (RULES.md 64.5): system, w którym efekt zdolności dzieje się na planszy. Tylko ta
informacja pozwala animacji frakcyjnej trafić we właściwy kafel; bez niej efekt spada do celu
zapasowego przepisu. Podawaj wyłącznie dane publiczne (nigdy zawartości ręki).

``planet``: the planet inside that system where the effect happens (RULES.md 64.5). A signature
draws its mark on that planet, not between the planets of the hex; without one it keeps the
system centre.

``units``: base types with counts of the units the effect actually placed, in the order of
placing (RULES.md 64.5), e.g. ``{"destroyer": 1}``; it also names the ships that really ROLLED
(Ambush, Devotion), so their dice and their sprites agree. A signature draws those units and
nothing else; an empty mapping means nothing was placed (no sprite at all) and an absent field
(an old save) keeps the glyph's default specimen. Only public board facts belong here.

``victim``: the player the effect took something from (RULES.md 64.5), e.g. the infantry
Indoctrination replaces or the command token Edict takes. A signature shows that player's piece
(and its colour) instead of guessing who stands on the planet; without it (an old save) the mark
keeps the guess. Only public board facts belong here.

``lost``: base types with counts of the units the effect DESTROYED or CAPTURED (RULES.md 64.5),
e.g. ``{"cruiser": 1}`` for Exotrireme II or Devour; the owner of those units is ``victim``. A
signature draws those real sprites in the victim's colour instead of its plain silhouette. An
empty mapping means nothing was lost; an absent field (an old save) keeps the silhouette. Only
public board facts belong here. ONE exception (R64.5): Ipswitch's Sleeper Cell puts the ships it
SALVAGED off the wrecks (copies the hero placed, not ships it destroyed) into ``lost`` too, because
the shared ``salvage`` glyph draws one plate set per ship taken; no other effect may use the field
that way.

``marker``: an opaque routing tag for a note that continues a hero's own scene instead of opening
a new one (RULES.md 64.5), e.g. ``sleeper_taken`` for the batch of ships Sleeper Cell hauls out of
the wrecks in a later entry (T-0172). It never gates behaviour. The frontend reads the one known
value (``SLEEPER_TAKEN``, mirrored by a guard test) as "this note replays only the battle layer of
the hero whose card is already purged" - no portrait scene and no ``diceGate``. An absent field (an
old save or any ordinary note) means the ordinary route; a note never opens a hero scene by its
component id alone.

``lapsed`` (T-0268): the note is not an ability use but the DROP of a mandatory offer that can no
longer resolve - the feed reads it as the ``offer_lapsed`` fact with the short reason in
``detail``.
"""

from __future__ import annotations

from typing import Any

from src.core import rules_hooks
from src.core.game_state import GameState

_KEEP = 30  # tyle ostatnich notatek trzyma stan (feed liczy różnicę po ``seq``)


def note(
    state: GameState,
    player_id: str,
    component: str,
    detail: str = "",
    position: str | None = None,
    planet: str | None = None,
    units: dict[str, int] | None = None,
    victim: str | None = None,
    lost: dict[str, int] | None = None,
    marker: str | None = None,
    source_position: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Dopisuje notatkę „gracz użył komponentu ``component``” (MUTUJE klon).

    ``source_position`` = the system the acting units came from when the effect happens elsewhere
    (PAX Trrakan's remote AFB / bombardment, T-0235); ``position`` stays where it happens.

    ``extra`` = additional entry keys for a consumer that reads the note by its own flag
    instead of ``component`` (T-0422's cannot-pay secondary skip); same seq/cap bookkeeping.
    """
    state.ability_note_seq += 1
    entry: dict[str, Any] = {
        "seq": str(state.ability_note_seq), "player": player_id,
        "component": component, "detail": detail,
    }
    if position:
        entry["position"] = position
    if source_position:  # the units acted from another system: name it in the feed
        entry["source_position"] = source_position
    if planet:
        entry["planet"] = planet
    if units is not None:  # empty mapping is a fact too: nothing was placed
        entry["units"] = dict(units)
    if victim:  # a public fact: whose piece the effect took
        entry["victim"] = victim
    if lost is not None:  # a public fact: the base types destroyed or captured
        entry["lost"] = dict(lost)
    if marker:  # routing tag: the note continues its component's own scene (T-0172)
        entry["marker"] = marker
    if extra:
        entry.update(extra)
    state.ability_notes = [*state.ability_notes[-(_KEEP - 1):], entry]


def lapsed(state: GameState, player_id: str, component: str, reason: str) -> None:
    """Records that a MANDATORY offer of ``component`` was dropped unresolved (T-0268).

    The engine-wide policy (user decision 2026-12-09): a mandatory offer whose condition no longer
    holds, or whose effect a "cannot" forbids, is dropped instead of stalling the game - and the
    player has to SEE why. The entry rides the same list and ``seq`` as an ability note, but it
    carries ``lapsed=True`` and is read in the feed as the ``offer_lapsed`` fact, never as
    ``ability_used`` (nothing was used).
    """
    state.ability_note_seq += 1
    entry: dict[str, Any] = {
        "seq": str(state.ability_note_seq), "player": player_id,
        "component": component, "detail": reason, "lapsed": True,
    }
    state.ability_notes = [*state.ability_notes[-(_KEEP - 1):], entry]


def note_point(
    state: GameState, player_id: str, point: str, detail: str = "",
    position: str | None = None, planet: str | None = None,
    units: dict[str, int] | None = None, victim: str | None = None,
    lost: dict[str, int] | None = None, *, source_position: str | None = None,
) -> None:
    """Notatka dla każdego komponentu gracza, którego hook działa w punkcie ``point``."""
    for hook in rules_hooks.hooks_at(point, state, player_id):
        if hook.covers:
            note(state, player_id, hook.covers, detail, position, planet, units, victim, lost,
                 source_position=source_position)
