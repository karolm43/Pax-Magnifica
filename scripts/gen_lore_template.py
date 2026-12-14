"""Card lore template: ``frontend/src/entities/lore/cardLore.ts`` (and PAX lore, T-0082).

The user writes the flavour text into the empty slots; the script ADDS missing entries and
NEVER touches a text that is already written. Action cards, relics, exploration, systems and
planets start with the flavour from the game data (``flavorText``); from then on that text is
edited only here.

Which cards get an entry = the cards the ENGINE really uses (not "everything from the enabled
sources"):

- agendas/objectives: the active decks (``core.objectives.deck_card_ids``) without the 13
  agendas removed by Prophecy of Kings;
- leaders/abilities/faction notes: the faction lists from the registry (with TE replacements,
  e.g. ``xxchahero-te``);
- technologies: ``technology.generic_pool`` (newest Omega version) plus faction technologies
  (without those replaced by TE breakthroughs, e.g. ``iihq``).

An empty entry of a card the engine no longer uses disappears; an entry with text stays
(with a warning).

Absol agenda deck: cards with the same name as an official card are errata IN PLACE (official
id, Absol text) and read the official card's lore; only the new Absol cards get their own slots.

Entry format (one line, JSON string): ``"id": "text", // Card name``.
Run: ``uv run python scripts/gen_lore_template.py``.

PAX mode (``--pax``, T-0082): writes ``frontend/src/entities/lore/paxLore.ts`` and the generated
audit ``docs/PAX_LORE_AUDIT.md`` instead of ``cardLore.ts``. ``paxLore`` is read only in a PAX
1.0 game (``decks.content_set``), before ``cardLore``; an official game never reads it. Entries
are keyed by the component id the game shows: the official id for an in-place PAX errata
(``"conscription"``) and the PAX id for a card that exists only in PAX (``"absol_pax"``). New
PAX cards get an EMPTY slot (T-0083 writes those texts); a Black Spectrum card gets its data
``flavorText`` when that text differs from the lore shown today.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.audit import pax_coverage as coverage  # noqa: E402
from src.core import variants  # noqa: E402
from src.core.components import ComponentCategory  # noqa: E402
from src.core.game_setup import common_promissory_note_ids  # noqa: E402
from src.core.objectives import deck_card_ids  # noqa: E402
from src.core.registry import StaticDataRegistry  # noqa: E402
from src.core.technology import generic_pool  # noqa: E402

OUT = ROOT / "frontend" / "src" / "entities" / "lore" / "cardLore.ts"
PAX_OUT = ROOT / "frontend" / "src" / "entities" / "lore" / "paxLore.ts"
PAX_AUDIT_OUT = ROOT / "docs" / "PAX_LORE_AUDIT.md"

# kind -> (asset folder, id field, section comment)
KINDS: dict[str, tuple[str, str, str]] = {
    "leader": ("leaders", "id", "Leaders (agent / commander / hero)"),
    "agenda": ("agendas", "alias", "Agendas (official deck + new Absol cards)"),
    "promissoryNote": ("promissory_notes", "alias", "Promissory notes"),
    "publicObjective": ("public_objectives", "alias", "Public objectives"),
    "secretObjective": ("secret_objectives", "alias", "Secret objectives"),
    "technology": ("technologies", "alias", "Technologies"),
    "breakthrough": ("breakthroughs", "alias", "Breakthroughs (Thunder's Edge)"),
    "ability": ("abilities", "id", "Faction abilities"),
    "attachment": ("attachments", "id", "Attachments (planet tokens)"),
    "feature": ("tokens", "id", "Map features: anomalies, wormholes, borders and board tokens"),
    "unit": ("units", "id", "Faction units (flagships, mechs, unique ships/ground forces)"),
    "actionCard": ("action_cards", "alias", "Action cards"),
    "relic": ("relics", "alias", "Relics"),
    "exploration": ("explores", "id", "Exploration cards"),
    "plot": ("genericcards", "alias", "Plot cards (Firmament / Obsidian)"),
    "system": ("", "id", "Systems (map tiles)"),
    "planet": ("", "id", "Planets"),
}
# Kinds whose flavour already exists in the game data: the JSON field ``flavorText`` /
# ``flavourText``, or the generated TS files (systems, planets). It lands in the slot as a
# STARTING HINT - from then on you edit it only in cardLore.ts (a written text always wins).
PREFILLED = {"actionCard", "relic", "exploration", "system", "planet"}
# Kinds from the TS data (not in assets/data): file and name field.
TS_KINDS = {
    "system": ROOT / "frontend" / "src" / "entities" / "data" / "systems.ts",
    "planet": ROOT / "frontend" / "src" / "entities" / "data" / "planets.ts",
}

# Official sources (assets/enabled_sources.json) - only their tokens and attachments get slots.
OFFICIAL_SOURCES = {"base", "pok", "codex1", "codex2", "codex3", "codex4", "thunders_edge"}
# Map features that are not a token in the assets: field id -> name (keys match featureRules.ts).
STATIC_FEATURES = {
    "wormhole_alpha": "Alpha Wormhole",
    "wormhole_beta": "Beta Wormhole",
    "wormhole_gamma": "Gamma Wormhole",
    "wormhole_delta": "Delta Wormhole",
    "wormhole_epsilon": "Epsilon Wormhole",
    "void_tether": "Void Tether (border)",
    "spatial_tear": "Spatial Tear (border)",
}
# Token variants/duplicates (other versions of the same thing; wormhole tokens get own slots).
SKIPPED_TOKENS = {
    "custodianvp", "custc1", "custvpc1", "gamma", "creussalpha", "creussbeta", "creussgamma",
    "anomaly", "big_obelisk",
}


def _clean_flavour(text: object) -> str:
    """Flavour from the data: without the ``*...*`` italics (components never show them)."""
    return re.sub(r"^\*+|\*+$", "", str(text or "").strip()).strip()


def _normalize(text: str) -> str:
    return " ".join(text.split())


_TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    """Words of a text, lowercased - punctuation and encoding artefacts do not count."""
    return _TOKEN.findall(text.lower())


_TS_BLOCK = re.compile(r"\n  \{\n")
_TS_STR = r'("(?:[^"\\]|\\.)*")'


def _ts_items(kind: str) -> list[dict[str, str]]:
    """Entries of a generated TS file (systems/planets): id, name, source, flavourText."""
    out: list[dict[str, str]] = []
    for block in _TS_BLOCK.split(TS_KINDS[kind].read_text(encoding="utf-8"))[1:]:
        item: dict[str, str] = {}
        block = "\n" + block  # the split ate the newline before the first field
        for field in ("id", "name", "source", "flavourText"):
            m = re.search(rf'\n    "?{field}"?:\s*{_TS_STR}', block)
            if m:
                item[field] = json.loads(m.group(1))
        if item.get("id"):
            out.append(item)
    return out


def _prefill(kind: str) -> dict[str, str]:
    """Existing flavour of official cards ``id -> text`` (non-empty only)."""
    out: dict[str, str] = {}
    if kind in TS_KINDS:
        for item in _ts_items(kind):
            text = _clean_flavour(item.get("flavourText"))
            if item.get("source") in OFFICIAL_SOURCES and text:
                out.setdefault(item["id"], text)
        return out
    folder, key, _ = KINDS[kind]
    for path in sorted((ROOT / "assets" / "data" / folder).glob("*.json")):
        for item in json.loads(path.read_text(encoding="utf-8")):
            if not isinstance(item, dict) or item.get("source") not in OFFICIAL_SOURCES:
                continue
            text = _clean_flavour(item.get("flavorText") or item.get("flavourText"))
            if item.get(key) and text:
                out.setdefault(str(item[key]), text)
    return out


def _official_plots() -> set[str]:
    """Plot cards of the official sources (genericcards with ``cardType == plot``)."""
    out: set[str] = set()
    for path in (ROOT / "assets" / "data" / "genericcards").glob("*.json"):
        for item in json.loads(path.read_text(encoding="utf-8")):
            if (
                isinstance(item, dict)
                and item.get("cardType") == "plot"
                and item.get("source") in OFFICIAL_SOURCES
            ):
                out.add(str(item["alias"]))
    return out


def _official_ids(folder: str) -> set[str]:
    out: set[str] = set()
    for path in (ROOT / "assets" / "data" / folder).glob("*.json"):
        for item in json.loads(path.read_text(encoding="utf-8")):
            if isinstance(item, dict) and item.get("source") in OFFICIAL_SOURCES and item.get("id"):
                out.add(str(item["id"]))
    return out


def _explored_attachments() -> set[str]:
    """Attachments printed by official exploration cards (their source is empty = base/pok)."""
    out: set[str] = set()
    for path in (ROOT / "assets" / "data" / "explores").glob("*.json"):
        for item in json.loads(path.read_text(encoding="utf-8")):
            if isinstance(item, dict) and item.get("source") in OFFICIAL_SOURCES:
                att = item.get("attachmentId")
                if att:
                    out.add(str(att))
    return out


# Generic units: the unit card reads the base id's slot (upgrades inherit it).
GENERIC_UNITS = {
    "fighter", "infantry", "destroyer", "cruiser", "carrier",
    "dreadnought", "warsun", "pds", "spacedock",
}

# Units from breakthroughs/relics (outside the faction lists) with their own card in the game.
# The Cavalry has no slot: its unit card reads the "The Cavalry" note's lore (``lookupLore.ts``).
EXTRA_UNITS = {"mentak_cruiser3", "naaz_voltron", "plenaryorbital", "tyrantslament"}
# The same unit under another id: reads the pointed card's slot (like Absol agendas).
UNIT_ALIASES = {
    "absol_naaz_mech_space": "naaz_mech_space",
    "naalu_mech": "naalu_mech_te",
    "naalu_mech_omega": "naalu_mech_te",
}

# PAX cards (Absol + Black Spectrum) that need their own slot instead of an alias to an official
# card (kept for the official template; the PAX file is a separate map now).
PAX_RELIC_OWN = {
    "absol_codex",
    "absol_luxarchtreatise",
    "absol_nanoforge",
    "absol_plenaryorbital",
    "absol_shardofthethrone2",
    "absol_shardofthethrone3",
    "absol_syncretone",
    "absol_tyrantslament",
}
PAX_PROMISSORY_OWN = {
    "bsp_arborec_alliance",
    "bsp_argent_alliance",
    "bsp_ghost_alliance",
    "bsp_l1z1x_alliance",
    "bsp_letnev_alliance",
    "bsp_mentak_alliance",
    "bsp_muaat_alliance",
    "bsp_sol_alliance",
    "bsp_winnu_alliance",
    "bsp_xxcha_alliance",
}
# PAX card aliases in decks with their own ids (relics, BSP action cards, BSP exploration).
PAX_ALIASES: dict[str, dict[str, str]] = {
    "relic": {
        "absol_dominusorb": "dominusorb",
        "absol_dynamiscore": "dynamiscore",
        "absol_emelpar": "emelpar",
        "absol_emphidia": "emphidia",
        "absol_jr": "titanprototype",
        "absol_mawofworlds": "mawofworlds",
        "absol_obsidian": "obsidian",
        "absol_prophetstears": "prophetstears",
        "absol_quantumcore": "quantumcore",
        "absol_shardofthethrone1": "shard",
        "absol_stellarconverter": "stellarconverter",
        "absol_thalnos": "thalnos",
        "bsp_emelpar": "emelpar",
        "bsp_heartofixth": "heartofixth",
        "bsp_lightrailordnance": "lightrailordnance",
        "bsp_nanoforge": "nanoforge",
        "bsp_prophetstears": "prophetstears",
        "bsp_stellarconverter": "stellarconverter",
        "bsp_thalnos": "thalnos",
    },
    "actionCard": {
        "bsp_bribery": "bribery",
        "bsp_confusing_legal": "confusing",
        "bsp_construction_rider": "const_rider",
        "bsp_direct_hit1": "dh1",
        "bsp_direct_hit2": "dh2",
        "bsp_direct_hit3": "dh3",
        "bsp_direct_hit4": "dh4",
        "bsp_ghost_squad": "ghost_squad",
        "bsp_hack_election": "hack",
        "bsp_overrule": "overrule",
        "bsp_salvage": "salvage",
        "bsp_tactical_bombardment": "tactical",
    },
    "exploration": {
        "bsp_abandoned_warehouses1": "aw4",
        "bsp_abandoned_warehouses2": "aw1",
        "bsp_abandoned_warehouses3": "aw2",
        "bsp_abandoned_warehouses4": "aw3",
        "bsp_demilitarized_zone": "dmz",
        "bsp_freelancers1": "frln2",
        "bsp_freelancers2": "frln3",
        "bsp_freelancers3": "frln1",
    },
}

HEADER = (
    "// Pola na lore (flavour) kart — WPISUJE UŻYTKOWNIK. Pusty string = brak"
    " (nic się nie wyświetla).",
    "// Jeden wpis = jedna linia, tekst w cudzysłowie: \"id\": \"Twój tekst.\", // Nazwa karty",
    "// Skrypt scripts/gen_lore_template.py dopisuje brakujące karty i nie rusza wpisanych"
    " tekstów.",
    "// Lista = karty używane przez silnik (aktywne talie, frakcje, najnowsze wersje kart"
    " Codex/TE).",
    "// Karty akcji, relikty, eksploracja, systemy i planety: tekst startowy skopiowany z assetów"
    " AsyncTI4 — tu go edytujesz.",
    "// Pozostałe teksty w TYM folderze (entities/lore/): factionLore.ts (lore, cytaty, portrety"
    " frakcji),",
    "// factionVoiceLines.ts (kwestie frakcji w czacie), chronicleLore.ts (Kronika Imperium),",
    "// battleLore.ts (opisy bitew w oknie wyniku i w kronice).",
)

PAX_HEADER = (
    "// PAX 1.0 card lore — PAX-ONLY. Empty string = no text (nothing is shown).",
    "// One entry per line, the text in quotes: \"id\": \"Your text.\", // Card name",
    "// scripts/gen_lore_template.py --pax adds the missing ids and never overwrites written text.",
    "// Keys are the component ids the game shows: the official id for an in-place PAX errata",
    "// (e.g. \"conscription\"), the PAX id for a card that exists only in PAX (\"absol_pax\").",
    "// A PAX game reads paxLore first and cardLore second (entities/lore/lookupLore.ts); an",
    "// official game never reads this file. Audit: docs/PAX_LORE_AUDIT.md (generated).",
)

_ENTRY = re.compile(r'^\s*"([^"]+)":\s*("(?:[^"\\]|\\.)*"),(?:\s*//\s*(.*))?$')
_MAP_HEAD = re.compile(r"^const (\w+): LoreMap = \{")
_ALIAS_HEAD = re.compile(r"^export const LORE_ALIASES")
_ALIAS_GROUP = re.compile(r"^  (\w+): \{")
_ALIAS_ENTRY = re.compile(r'^    "([^"]+)":\s*"([^"]+)",')


def parse_lore(text: str) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Written texts ``{kind: {id: JSON literal}}`` (empty too) and entry comments.

    The user may refine the comments (e.g. with the faction of a note); the script keeps them.
    """
    found: dict[str, dict[str, str]] = {}
    comments: dict[str, dict[str, str]] = {}
    kind: str | None = None
    for line in text.splitlines():
        head = _MAP_HEAD.match(line)
        if head:
            kind = head.group(1)
            found[kind] = {}
            comments[kind] = {}
        elif line.startswith("};"):
            kind = None
        elif kind and (m := _ENTRY.match(line)):
            found[kind][m.group(1)] = m.group(2)
            if m.group(3):
                comments[kind][m.group(1)] = m.group(3).strip()
    return found, comments


def parse_aliases(text: str) -> dict[str, dict[str, str]]:
    """``LORE_ALIASES`` of a lore file: ``{kind: {card id: id whose slot it reads}}``."""
    found: dict[str, dict[str, str]] = {}
    kind: str | None = None
    for line in text.splitlines():
        if _ALIAS_HEAD.match(line):
            kind = None
            continue
        group = _ALIAS_GROUP.match(line)
        if group and group.group(1) in KINDS:
            kind = group.group(1)
            found[kind] = {}
            continue
        if kind and (m := _ALIAS_ENTRY.match(line)):
            found[kind][m.group(1)] = m.group(2)
    return found


def _read_lore(path: Path) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    if not path.exists():
        return {}, {}
    return parse_lore(path.read_text(encoding="utf-8"))


def _labels(kind: str) -> dict[str, str]:
    """Comment labels: ``id -> name`` from ALL asset files of the kind."""
    folder, key, _ = KINDS[kind]
    out: dict[str, str] = {}
    if kind in TS_KINDS:
        for item in _ts_items(kind):
            out.setdefault(item["id"], item.get("name", "").replace("\n", " "))
        return out
    for path in sorted((ROOT / "assets" / "data" / folder).glob("*.json")):
        for item in json.loads(path.read_text(encoding="utf-8")):
            if isinstance(item, dict) and item.get(key):
                label = str(item.get("name", "")).replace("\n", " ")
                if kind == "unit":  # unit name + faction and base type
                    owner = item.get("faction", "generic")
                    label += f" ({owner} {item.get('baseType', '')})".rstrip()
                if kind == "leader":  # a leader's name says little - add faction and role
                    label += f" ({item.get('faction', '?')} {item.get('type', '')})".rstrip()
                if item.get("source") == "absol":
                    label += " [Absol]"
                elif item.get("source") == "black_spectrum":
                    label += " [BSP]"
                out.setdefault(str(item[key]), label)
    out.update(STATIC_FEATURES if kind == "feature" else {})
    return out


def _used(registry: StaticDataRegistry) -> dict[str, set[str]]:
    """Card ids the engine uses in a game (official decks, faction lists)."""
    factions = list(registry.factions.values())
    techs = set(generic_pool(registry))
    for f in factions:
        techs.update(f.faction_tech, f.starting_tech, f.starting_tech_options)
    return {
        "leader": {lid for f in factions for lid in f.leaders},
        "agenda": set(deck_card_ids(registry, "agenda")),
        "promissoryNote": {n for f in factions for n in f.promissory_notes}
        | set(common_promissory_note_ids(registry, "<color>")),
        "publicObjective": set(deck_card_ids(registry, "public_stage_1_objective"))
        | set(deck_card_ids(registry, "public_stage_2_objective")),
        "secretObjective": set(deck_card_ids(registry, "secret_objective")),
        "technology": {t for t in techs if t in registry.technologies},
        "breakthrough": set(registry.breakthroughs),
        "ability": {a for f in factions for a in f.abilities},
        # "...stat" variants (attribute bonus) read the base card's slot
        "attachment": {
            a
            for a in _official_ids("attachments") | _explored_attachments()
            if not a.endswith("stat")
        },
        "feature": (_official_ids("tokens") - SKIPPED_TOKENS) | set(STATIC_FEATURES),
        "unit": {u for f in factions for u in f.units if registry.units[u].faction}
        | GENERIC_UNITS,
        # every card in the game gets a slot, also without flavour in the assets (+ flavour ones)
        "actionCard": set(deck_card_ids(registry, "action_card")) | set(_prefill("actionCard")),
        "relic": set(deck_card_ids(registry, "relic")) | set(_prefill("relic")),
        "exploration": _official_ids("explores"),
        "plot": _official_plots(),
        "system": {
            i["id"]
            for i in _ts_items("system")
            if i.get("source") in OFFICIAL_SOURCES and i.get("name")
        },
        "planet": {
            i["id"] for i in _ts_items("planet") if i.get("source") in OFFICIAL_SOURCES
        },
    }


def _absol_agendas() -> tuple[set[str], dict[str, str]]:
    """Absol agenda deck: ``(new cards with their own slot, aliases)``.

    Absol agendas with an official namesake are errata in place (official id), so they need no
    alias; only the cards without a counterpart get their own slots (incl. 4 Emergency Session
    copies).
    """
    manifest = variants.pax_manifest()
    if manifest is None:
        return set(), {}
    cards = manifest.cards.get(ComponentCategory.AGENDA, {})
    replaced = manifest.replaces.get(ComponentCategory.AGENDA, {})
    return {card for card in cards if card not in replaced}, {}


def _lore_lines(
    kind: str,
    literals: dict[str, str],
    labels: dict[str, str],
    comments: dict[str, str],
) -> list[str]:
    """``/** section */`` + one ``const <kind>: LoreMap`` map, sorted by label."""
    title = KINDS[kind][2]
    if not literals:
        return [f"/** {title}. */", f"const {kind}: LoreMap = {{}};", ""]
    lines = [f"/** {title}. */", f"const {kind}: LoreMap = {{"]
    for cid in sorted(literals, key=lambda c: ((labels.get(c) or c).lower(), c)):
        text = comments.get(cid) or labels.get(cid)
        comment = f" // {text}" if text else ""
        lines.append(f"  {json.dumps(cid)}: {literals[cid]},{comment}")
    lines += ["};", ""]
    return lines


# --- PAX 1.0 (T-0082) -------------------------------------------------------------------------

# Manifest category -> lore kind of ``cardLore.ts`` / ``paxLore.ts``.
CATEGORY_KIND: dict[ComponentCategory, str] = {
    ComponentCategory.ACTION_CARD: "actionCard",
    ComponentCategory.AGENDA: "agenda",
    ComponentCategory.BREAKTHROUGH: "breakthrough",
    ComponentCategory.EXPLORATION: "exploration",
    ComponentCategory.GENERIC_CARD: "plot",
    ComponentCategory.LEADER: "leader",
    ComponentCategory.PROMISSORY_NOTE: "promissoryNote",
    ComponentCategory.PUBLIC_OBJECTIVE: "publicObjective",
    ComponentCategory.SECRET_OBJECTIVE: "secretObjective",
    ComponentCategory.RELIC: "relic",
    ComponentCategory.TECHNOLOGY: "technology",
    ComponentCategory.UNIT: "unit",
}


@dataclass(frozen=True)
class PaxCard:
    """One entry of ``assets/config/pax.json`` (one row of the audit)."""

    entry_id: str
    game_id: str
    category: ComponentCategory
    kind: str
    name: str
    source: str
    flavor: str
    official_id: str | None
    change_class: str
    text: str
    unit_base: str | None = None


def _pax_manifest() -> variants.PaxManifest:
    manifest = variants.pax_manifest()
    if manifest is None:
        raise SystemExit("assets/config/pax.json is missing - the PAX mode needs the manifest.")
    return manifest


def pax_cards() -> list[PaxCard]:
    """Every PAX entry with its card data, change class and the id the game shows."""
    manifest = _pax_manifest()
    tables = coverage._load_entries(
        config.DATA_DIR, frozenset(config.load_enabled_sources())
    )
    out: list[PaxCard] = []
    for category, chosen in manifest.cards.items():
        # Map tiles and their planets (R67 67.15) have no lore card row.
        kind = CATEGORY_KIND.get(category)
        if kind is None:
            continue
        table = tables[category]
        for entry_id in sorted(chosen):
            entry = table.get(entry_id)
            if entry is None:  # a manifest id with no asset entry: not a card we can show
                continue
            official_id = coverage._target(manifest, category, entry_id, entry)
            official = table.get(official_id) if official_id else None
            change = (
                coverage.classify_text(official, entry, category)
                if official is not None
                else coverage.CLASS_NO_OFFICIAL
            )
            unit_base = None
            if kind == "unit":
                base = entry.get("upgradesFromUnitId") or (official or {}).get(
                    "upgradesFromUnitId"
                )
                unit_base = base if isinstance(base, str) and base else None
            out.append(
                PaxCard(
                    entry_id=entry_id,
                    game_id=official_id or entry_id,
                    category=category,
                    kind=kind,
                    name=_normalize(str(entry.get("name") or entry_id)),
                    source=str(entry.get("source") or ""),
                    flavor=_clean_flavour(
                        entry.get("flavorText") or entry.get("flavourText")
                    ),
                    official_id=official_id,
                    change_class=change,
                    text=_normalize(coverage._text(category, entry)),
                    unit_base=unit_base,
                )
            )
    return out


def pax_labels(cards: list[PaxCard], manifest: variants.PaxManifest) -> dict[str, dict[str, str]]:
    """Comment labels for the PAX file: ``{kind: {game id: name [source badge]}}``."""
    labels: dict[str, dict[str, str]] = {kind: {} for kind in KINDS}
    for card in cards:
        badge = manifest.badges.get(card.source)
        labels[card.kind].setdefault(
            card.game_id, f"{card.name} [{badge}]" if badge else card.name
        )
    return labels


def pax_lore_entries(
    cards: list[PaxCard],
    card_lore: dict[str, dict[str, str]],
) -> dict[str, dict[str, str]]:
    """Lore slots of the PAX set: ``{kind: {game id: prefilled text or ""}}``.

    A new PAX card (no official counterpart) gets an empty slot - its text is written by hand
    (T-0083). A Black Spectrum card gets its data ``flavorText`` when that text says something
    else than the lore shown today (``cardLore``); encoding and punctuation artefacts do not
    count, so a reprint keeps the official text.
    """
    entries: dict[str, dict[str, str]] = {kind: {} for kind in KINDS}
    for card in cards:
        slots = entries[card.kind]
        if card.game_id in slots:
            continue  # copies of one component (Shard of the Throne) share the lore slot
        if card.official_id is None:
            slots[card.game_id] = ""
            continue
        if card.source != "black_spectrum" or not card.flavor:
            continue
        literal = card_lore.get(card.kind, {}).get(card.game_id)
        shown = json.loads(literal) if literal else ""
        if _tokens(card.flavor) != _tokens(shown):
            slots[card.game_id] = card.flavor
    return entries


def render_pax_lore(
    existing: dict[str, dict[str, str]] | None = None,
    comments: dict[str, dict[str, str]] | None = None,
) -> str:
    """Builds ``paxLore.ts``: computed slots, written texts kept verbatim."""
    if existing is None:
        existing, parsed_comments = _read_lore(PAX_OUT)
        comments = parsed_comments
    comments = comments or {}
    manifest = _pax_manifest()
    cards = pax_cards()
    card_lore, _ = _read_lore(OUT)
    computed = pax_lore_entries(cards, card_lore)
    labels = pax_labels(cards, manifest)
    lines = [
        *PAX_HEADER,
        "",
        'import type { LoreKind, LoreMap } from "./cardLore";',
        "",
    ]
    for kind in KINDS:
        slots = computed[kind]
        literals = {
            cid: (json.dumps(text, ensure_ascii=False) if text else '""')
            for cid, text in slots.items()
        }
        for cid, literal in existing.get(kind, {}).items():
            if cid in literals or literal != '""':
                literals[cid] = literal
                if cid not in labels[kind]:
                    print(f"Note: paxLore {kind}:{cid} has text, not a PAX card of that kind.")
        lines += _lore_lines(kind, literals, labels[kind], comments.get(kind, {}))
    lines.append("export const PAX_LORE = {")
    lines += [f"  {kind}," for kind in KINDS]
    lines += [
        "} as const satisfies Record<LoreKind, LoreMap>;",
        "",
    ]
    return "\n".join(lines)


def _cell(text: str) -> str:
    """Markdown table cell: no pipe, no newline."""
    return _normalize(text).replace("|", "/")


def _lore_of(
    kind: str, game_id: str, maps: dict[str, dict[str, str]], aliases: dict[str, dict[str, str]]
) -> str:
    """Text of a lore map for a game id, following its alias; ``""`` when there is none."""
    key = aliases.get(kind, {}).get(game_id, game_id)
    literal = maps.get(kind, {}).get(key)
    return json.loads(literal) if literal else ""


def render_pax_audit(existing: dict[str, dict[str, str]] | None = None) -> str:
    """Builds ``docs/PAX_LORE_AUDIT.md`` - one row per PAX card, official lore vs card text."""
    if existing is None:
        existing, _ = _read_lore(PAX_OUT)
    cards = pax_cards()
    card_lore, _ = _read_lore(OUT)
    aliases = parse_aliases(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}

    def shown(card: PaxCard) -> str:
        """Lore the card shows today: its own slot, else the base unit's (``unitLoreId``)."""
        own = _lore_of(card.kind, card.game_id, card_lore, aliases)
        if own or not card.unit_base:
            return own
        return _lore_of(card.kind, card.unit_base, card_lore, aliases)

    def pax_text(card: PaxCard) -> str:
        """PAX-only text of the card (the same base-unit fallback as ``shown``)."""
        for key in (card.game_id, card.unit_base):
            literal = existing.get(card.kind, {}).get(key) if key else None
            if literal and json.loads(literal):
                return json.loads(literal)
        return ""

    rows: dict[str, list[tuple[PaxCard, str, str]]] = {kind: [] for kind in KINDS}
    for card in cards:
        rows[card.kind].append((card, shown(card), pax_text(card)))
    no_lore = [row for group in rows.values() for row in group if not row[1] and not row[2]]
    no_pax = [row for group in rows.values() for row in group if not row[2]]
    lines = [
        "# PAX 1.0 lore audit (generated - do not edit by hand)",
        "",
        "Generated by: `uv run python scripts/gen_lore_template.py --pax --write`.",
        "Sources: `assets/config/pax.json` (PAX cards), `assets/data` (PAX card texts and",
        "flavour), `frontend/src/entities/lore/cardLore.ts` (lore shown today) and",
        "`frontend/src/entities/lore/paxLore.ts` (PAX-only lore). Rules: `docs/rules/R67.md`.",
        "",
        "One row per PAX entry of the manifest, so copies of one card (Direct Hit, Emergency",
        "Session, Shard of the Throne) have their own row. Cards a PAX deck keeps from the",
        "official set are not listed: they show official lore and need no PAX text.",
        "",
        "**Lore shown today** = the `cardLore` text a game shows now (the official lore for an",
        "in-place errata, the card's own text for a PAX-only id). **PAX lore** = a non-empty",
        "`paxLore` entry: the text a PAX game shows instead. An empty entry is a slot waiting for",
        "a text (T-0083).",
        "",
        f"**PAX cards with no lore at all: {len(no_lore)}.**",
        "",
        f"PAX cards without a PAX lore text: {len(no_pax)} of {len(cards)}."
        " `Change class` is the heuristic diff of `docs/PAX_COVERAGE.md`.",
        "",
    ]
    if no_lore:
        lines += ["## Cards with no lore at all", ""]
        for card, _, _ in no_lore:
            lines.append(f"- `{card.entry_id}` {_cell(card.name)} ({card.category.value})")
        lines.append("")
    for kind in KINDS:
        group = rows[kind]
        if not group:
            continue
        group = sorted(group, key=lambda row: (row[0].name.lower(), row[0].entry_id))
        lines += [
            f"## {KINDS[kind][2]} ({len(group)})",
            "",
            "| Id | Name | Source | Change class | Official id | Lore shown today | PAX lore "
            "| Lore shown today (text) | PAX card text |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for card, official, pax in group:
            lines.append(
                "| `{id}` | {name} | {source} | {change} | {official_id} | {has_official} "
                "| {has_pax} | {official_text} | {pax_text} |".format(
                    id=card.entry_id,
                    name=_cell(card.name),
                    source=card.source,
                    change=card.change_class,
                    official_id=f"`{card.game_id}`",
                    has_official="y" if official else "n",
                    has_pax="y" if pax else "n",
                    official_text=_cell(official) or "—",
                    pax_text=_cell(card.text),
                )
            )
        lines.append("")
    return "\n".join(lines)


# --- CLI --------------------------------------------------------------------------------------


def _main_official(write: bool) -> None:
    existing, comments = _read_lore(OUT)
    used = _used(StaticDataRegistry())
    labels = {kind: _labels(kind) for kind in KINDS}
    absol_own, absol_aliases = _absol_agendas()
    used["agenda"] |= absol_own
    used["unit"] |= EXTRA_UNITS
    used["relic"] |= PAX_RELIC_OWN
    used["promissoryNote"] |= PAX_PROMISSORY_OWN

    lines = [
        *HEADER,
        "",
        "export type LoreMap = Record<string, string>;",
        "",
    ]
    for kind in KINDS:
        prefill = _prefill(kind) if kind in PREFILLED else {}
        literals = {
            cid: json.dumps(prefill[cid], ensure_ascii=False) if cid in prefill else '""'
            for cid in used[kind]
        }
        for cid, literal in existing.get(kind, {}).items():
            if cid in literals or literal != '""':
                literals[cid] = literal
                if cid not in used[kind]:
                    print(f"UWAGA: {kind}:{cid} ma tekst, ale silnik już tej karty nie używa")
        lines += _lore_lines(kind, literals, labels[kind], comments.get(kind, {}))

    lines.append("export const CARD_LORE = {")
    lines += [f"  {kind}," for kind in KINDS]
    lines += [
        "} as const satisfies Record<string, LoreMap>;",
        "",
        "export type LoreKind = keyof typeof CARD_LORE;",
        "",
    ]

    lines.append("/** Ta sama karta pod innym id — czyta lore wskazanej karty. */")
    lines.append(
        "export const LORE_ALIASES: "
        "Partial<Record<LoreKind, Readonly<Record<string, string>>>> = {"
    )
    alias_groups: dict[str, dict[str, str]] = {
        "agenda": absol_aliases,
        "unit": UNIT_ALIASES,
        **PAX_ALIASES,
    }
    for alias_kind, mapping in alias_groups.items():
        lines.append(f"  {alias_kind}: {{")
        for cid, target in sorted(mapping.items()):
            comment = labels[alias_kind].get(cid, "")
            lines.append(f"    {json.dumps(cid)}: {json.dumps(target)}, // {comment}")
        lines.append("  },")
    lines += ["};", ""]

    if not write:
        print(
            f"OK (dry run; Absol aliases: {len(absol_aliases)}, "
            f"new Absol: {len(absol_own)})"
        )
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"wrote {OUT.relative_to(ROOT)} (Absol aliases: {len(absol_aliases)}, "
        f"new Absol: {len(absol_own)})"
    )


def _main_pax(write: bool) -> None:
    cards = pax_cards()
    card_lore, _ = _read_lore(OUT)
    slots = pax_lore_entries(cards, card_lore)
    prefilled = sum(1 for group in slots.values() for text in group.values() if text)
    summary = f"PAX cards: {len(cards)}, prefilled PAX texts: {prefilled}"
    if not write:
        print(f"OK (dry run; {summary})")
        return
    PAX_OUT.parent.mkdir(parents=True, exist_ok=True)
    PAX_OUT.write_text(render_pax_lore(), encoding="utf-8", newline="\n")
    print(f"wrote {PAX_OUT.relative_to(ROOT)} ({summary})")
    PAX_AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    PAX_AUDIT_OUT.write_text(render_pax_audit(), encoding="utf-8", newline="\n")
    print(f"wrote {PAX_AUDIT_OUT.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate the card lore template.")
    parser.add_argument(
        "--check", action="store_true", help="build the template without writing any file"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the generated file(s) (the default; --check is the dry run)",
    )
    parser.add_argument(
        "--pax",
        action="store_true",
        help="PAX 1.0 lore: paxLore.ts + docs/PAX_LORE_AUDIT.md instead of cardLore.ts",
    )
    args = parser.parse_args(argv)
    if args.check and args.write:
        parser.error("--check and --write are mutually exclusive")
    if args.pax:
        _main_pax(write=not args.check)
    else:
        _main_official(write=not args.check)


if __name__ == "__main__":
    main()
