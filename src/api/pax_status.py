"""Per-card PAX automation status in the variant payload of web-data (T-0078, R67.8).

The frontend marks a PAX card that is not automated yet (``text-only``). The status lives
next to every variant entry (``entries[category][id].pax_status``) and only in a PAX game:
an official game advertises no variant entries at all, so it gets no such field.
"""

from __future__ import annotations

from src.core import variants
from src.core.registry import StaticDataRegistry


def annotate_variant_payload(
    registry: StaticDataRegistry, payload: dict[str, object] | None = None
) -> dict[str, object]:
    """Adds ``pax_status`` to every entry of a variant payload (T-0078).

    ``payload`` defaults to a fresh ``variants.ui_payload(registry)``; the given payload is
    annotated in place (the route passes no payload). An official registry is unchanged.
    The variant lookup reads the hooks registry bound to the game.
    """
    data = payload if payload is not None else variants.ui_payload(registry)
    if registry.content_set != variants.PAX:
        return data
    entries = data.get("entries")
    if not isinstance(entries, dict):
        return data
    for category, by_id in entries.items():
        if not isinstance(by_id, dict):
            continue
        for component_id, entry in list(by_id.items()):
            if not isinstance(entry, dict):
                continue
            key = f"{category}:{component_id}"
            by_id[component_id] = {
                **entry,
                "pax_status": variants.pax_component_status(registry, key),
            }
    return data
