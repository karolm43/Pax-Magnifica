"""Rules browser content: the dump alone, and the PAX 1.0 overlay on top of it.

PAX games read their own rulings (`docs/rules_pax/`, T-0188): a `##` heading present in
the PAX file replaces that official section, PAX-only headings are appended, and the
internal metadata (class tags, `src:` lines, `[C?]` points, open questions) never reaches
a player. An official game passes no PAX directory and reads the dump byte-for-byte.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src import config
from src.core import rules_content

RULES_DIR = config.RULES_DIR
PAX_DIR = config.RULES_PAX_DIR

#: Section of the dump that PAX rewrote for the same card (marked `[A]`/`[C]` in PAX).
REPLACED_HEADING = "Dominus Orb"
#: Card PAX did not change — the official ruling must survive untouched.
UNCHANGED_HEADING = "The Obsidian"
#: Card whose PAX name has no "The" where the dump has one.
RENAMED_HEADING = "The Quantumcore"


def _section(markdown: str, heading: str) -> str:
    """Body of a `## <heading>` section (up to the next `##`)."""
    marker = f"## {heading}\n"
    start = markdown.index(marker) + len(marker)
    rest = markdown[start:]
    end = rest.find("\n## ")
    return rest if end == -1 else rest[:end]


def _official(slug: str = "C_relics") -> str:
    return (RULES_DIR / f"{slug}.md").read_text(encoding="utf-8")


# --- Official game: the dump, unchanged ----------------------------------


def test_official_topic_is_the_dump_file_untouched() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics")

    assert topic.markdown == _official()
    assert topic.pax_headings == ()
    assert topic.title == "Relics"


def test_official_topic_ignores_a_pax_corpus_that_is_not_requested() -> None:
    """An official game never reads the PAX files, even when they sit next to the dump."""
    official = rules_content.load_topic(RULES_DIR, "C_relics")
    with_pax = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)

    assert official.markdown != with_pax.markdown
    assert "[A]" not in official.markdown
    assert "src:" not in official.markdown


# --- PAX game: merged topic ----------------------------------------------


def test_pax_replaces_a_section_the_dump_has() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    body = _section(topic.markdown, REPLACED_HEADING)

    # The PAX ruling text replaces the official one for the same card.
    assert "purge clause does not increase the distance" in body
    assert "does not increase the distance units may move" not in topic.markdown
    assert REPLACED_HEADING in {mark.heading for mark in topic.pax_headings}


def test_pax_carry_over_section_keeps_the_official_text_unmarked() -> None:
    """A card PAX did not change says "all official rulings apply unchanged" (decision 2026-12-07).

    Such a section replaces nothing: the dump's own rulings stay and the heading gets no mark.
    """
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    marks = {mark.heading for mark in topic.pax_headings}

    for heading in ("Book of Latvinia", "Circlet of the Void"):
        body = _section(topic.markdown, heading)
        assert "All official rulings apply unchanged" not in body
        assert heading not in marks
    assert "they will not research any technologies" in _section(
        topic.markdown, "Book of Latvinia"
    )


def test_pax_appends_cards_the_dump_lacks() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)

    for heading in ("Luxarch Treatise", "Plenary Orbital", "Tyrant's Lament"):
        assert _section(topic.markdown, heading).strip()


def test_pax_carry_over_point_does_not_hide_the_official_rulings() -> None:
    """A mixed section (`## Neuraloop`) keeps the dump's rulings and adds the PAX points."""
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    body = _section(topic.markdown, "Neuraloop")

    assert "A player may use *Neuraloop* to purge *Neuraloop* itself" in body
    assert "Purging the Plenary Orbital or Tyrant's Lament card removes the unit" in body
    assert "All official rulings apply unchanged" not in body
    assert "Neuraloop" in {mark.heading for mark in topic.pax_headings}


def test_pax_carry_over_rules_for_a_synthetic_corpus(tmp_path: Path) -> None:
    """Carry-over only → official, unmarked; carry-over + a point → official first, marked."""
    dump = tmp_path / "dump"
    pax = tmp_path / "pax"
    dump.mkdir()
    pax.mkdir()
    (dump / "C_relics.md").write_text(
        "# Relics\n\n"
        "## Unchanged Relic\n\n- Official unchanged ruling.\n\n"
        "## Mixed Relic\n\n- Official mixed ruling.\n\n"
        "## Changed Relic\n\n- Official changed ruling.\n",
        encoding="utf-8",
    )
    (pax / "C_relics.md").write_text(
        "# PAX 1.0 Relics\n\n"
        "## Unchanged Relic\n\n"
        "- [A] All official rulings apply unchanged: the numbers moved only.\n"
        "  src: card relics/absol_unchanged\n\n"
        "## Mixed Relic\n\n"
        "- [A] All official rulings apply unchanged, including the dice cases.\n"
        "  src: card relics/absol_mixed\n"
        "- [U] A new decision for this relic.\n"
        "  src: user 2026-12-07\n\n"
        "## Changed Relic\n\n"
        "- [C] A ruling of its own.\n"
        "  src: card relics/absol_changed\n",
        encoding="utf-8",
    )

    topic = rules_content.load_topic(dump, "C_relics", pax_dir=pax)
    marks = {mark.heading for mark in topic.pax_headings}

    assert "Official unchanged ruling." in _section(topic.markdown, "Unchanged Relic")
    assert "All official rulings apply unchanged" not in topic.markdown
    assert "Unchanged Relic" not in marks

    mixed = _section(topic.markdown, "Mixed Relic")
    assert "Official mixed ruling." in mixed
    assert "A new decision for this relic." in mixed
    assert mixed.index("Official mixed ruling.") < mixed.index("A new decision")
    assert "Mixed Relic" in marks

    assert "Official changed ruling." not in _section(topic.markdown, "Changed Relic")
    assert "A ruling of its own." in _section(topic.markdown, "Changed Relic")
    assert "Changed Relic" in marks


def test_pax_section_with_its_own_ruling_replaces_a_card_it_did_not_change() -> None:
    """The Obsidian is an identical reprint, but PAX adds rulings — so the section replaces."""
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    body = _section(topic.markdown, UNCHANGED_HEADING)

    assert "four scored or unscored" in body
    assert UNCHANGED_HEADING in {mark.heading for mark in topic.pax_headings}
    # The internal note explaining why the official section went is not shown.
    assert "identical reprint" not in body


def test_pax_matches_a_heading_that_differs_only_in_typography() -> None:
    """`Nano–Forge` / `The Prophet’s Tears` in the dump, ASCII names in the PAX file."""
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    headings = [mark.heading for mark in topic.pax_headings]

    assert "Nano–Forge" in headings
    assert "The Prophet’s Tears" in headings
    assert "Nano-Forge" not in headings


def test_pax_matches_a_heading_the_pax_file_names_without_the_article() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    body = _section(topic.markdown, RENAMED_HEADING)

    assert "Siphon moves the card, so the taker gains the relic" in body
    assert "## Quantumcore\n" not in topic.markdown


# --- Nothing internal reaches a player -----------------------------------


def test_pax_metadata_is_stripped() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    markdown = topic.markdown

    assert "src:" not in markdown
    for tag in ("[A]", "[B]", "[C]", "[C?]", "[U]"):
        assert tag not in markdown
    assert "Open questions" not in markdown
    assert "Implementation gaps" not in markdown
    assert "Classes:" not in markdown  # the PAX preamble legend
    # Internal notes naming the component or the dropped official rulings (decision 2026-12-07).
    assert "Official rulings dropped" not in markdown


def test_pax_internal_note_paragraphs_are_stripped(tmp_path: Path) -> None:
    """`Serves: …`, `Official rulings dropped: …` and `Reasoning: …` go with their rest."""
    dump = tmp_path / "dump"
    pax = tmp_path / "pax"
    dump.mkdir()
    pax.mkdir()
    (dump / "C_relics.md").write_text(
        "# Relics\n\n## Dominus Orb\n\n- Official.\n", encoding="utf-8"
    )
    (pax / "C_relics.md").write_text(
        "# PAX 1.0 Relics\n\n"
        "## Dominus Orb\n\n"
        "Serves: the Absol relic deck, the relic units and\n"
        "every relic that changes a movement value.\n\n"
        "Official rulings dropped: the heading is empty, so nothing is carried.\n\n"
        "- [A] A settled ruling.\n"
        "  src: card relics/absol_dominusorb; ticket T-0185\n"
        "- [C] A new ruling. Reasoning: T-0176 keeps only abilities out.\n"
        "  src: ticket T-0185\n"
        "Reasoning: this whole paragraph is internal.\n",
        encoding="utf-8",
    )

    topic = rules_content.load_topic(dump, "C_relics", pax_dir=pax)

    assert "Serves:" not in topic.markdown
    assert "every relic that changes a movement value" not in topic.markdown
    assert "Official rulings dropped" not in topic.markdown
    assert "A settled ruling." in topic.markdown
    assert "A new ruling." in topic.markdown
    assert "Reasoning" not in topic.markdown
    assert "this whole paragraph is internal" not in topic.markdown


def test_pax_ticket_ids_never_reach_a_player() -> None:
    """Every PAX page rendered in a PAX game is free of ticket ids and reasoning."""
    for slug in ("C_relics", "R_absol_rules"):
        markdown = rules_content.load_topic(
            RULES_DIR, slug, pax_dir=PAX_DIR
        ).markdown

        assert not re.search(r"T-\d{4}", markdown), slug
        assert "Reasoning" not in markdown, slug


def test_pax_page_has_no_leftover_working_notes() -> None:
    """The rewrite of `Metali Void Armaments` leaves no "nothing is carried" phrasing."""
    markdown = rules_content.load_topic(
        RULES_DIR, "C_relics", pax_dir=PAX_DIR
    ).markdown

    assert "nothing is carried" not in markdown
    assert "heading is empty" not in markdown


def test_pax_files_that_are_not_topics_are_rejected() -> None:
    """`README.md` and `SOURCE_*.md` are corpus notes, not topics: 404, never rendered."""
    for slug in ("README", "SOURCE_absol_faq"):
        with pytest.raises(FileNotFoundError):
            rules_content.load_topic(RULES_DIR, slug, pax_dir=PAX_DIR)


def test_pax_points_not_in_force_are_dropped(tmp_path: Path) -> None:
    """A `[C?]` point is a proposal, not a ruling: it is dropped with its `src:` line."""
    dump = tmp_path / "dump"
    pax = tmp_path / "pax"
    dump.mkdir()
    pax.mkdir()
    (dump / "C_relics.md").write_text(
        "# Relics\n\n## Dominus Orb\n\n- Official point.\n", encoding="utf-8"
    )
    (pax / "C_relics.md").write_text(
        "# PAX 1.0 Relics\n\n"
        "Classes legend.\n\n"
        "## Dominus Orb\n\n"
        "- [A] A settled ruling.\n"
        "  src: card relics/absol_dominusorb; tirules C_relics.md#Dominus Orb\n"
        "- [C?] A proposal nobody ruled on.\n"
        "  src: ticket T-0185\n"
        "- [U] A user decision.\n"
        "  src: user 2026-12-07\n",
        encoding="utf-8",
    )

    topic = rules_content.load_topic(dump, "C_relics", pax_dir=pax)

    assert "A settled ruling." in topic.markdown
    assert "A user decision." in topic.markdown
    assert "A proposal nobody ruled on." not in topic.markdown
    assert "ticket T-0185" not in topic.markdown
    assert "absol_dominusorb" not in topic.markdown


# --- Marks ----------------------------------------------------------------


def test_pax_headings_name_every_replaced_and_added_section() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    marks = {mark.heading: mark for mark in topic.pax_headings}

    assert REPLACED_HEADING in marks
    assert UNCHANGED_HEADING in marks  # every section PAX touched is marked
    assert "Luxarch Treatise" in marks
    # ... and every marked heading exists in the rendered page.
    for heading in marks:
        assert f"## {heading}\n" in topic.markdown


def test_pax_heading_carries_the_component_of_its_first_card_source() -> None:
    topic = rules_content.load_topic(RULES_DIR, "C_relics", pax_dir=PAX_DIR)
    marks = {mark.heading: mark for mark in topic.pax_headings}

    assert marks[REPLACED_HEADING].category == "relics"
    assert marks[REPLACED_HEADING].component_id == "absol_dominusorb"
    assert marks["Plenary Orbital"].category == "units"
    assert marks["Plenary Orbital"].component_id == "plenaryorbital"
    # A general section cites no card: the mark has no component to show.
    assert marks["Relics (general)"].category is None
    assert marks["Relics (general)"].component_id is None


# --- PAX-only topics ------------------------------------------------------


def test_pax_only_topic_is_readable_only_in_a_pax_game() -> None:
    with pytest.raises(FileNotFoundError):
        rules_content.load_topic(RULES_DIR, "R_absol_rules")

    topic = rules_content.load_topic(RULES_DIR, "R_absol_rules", pax_dir=PAX_DIR)

    assert topic.title == "Absol rule changes and agenda-phase rulings"
    assert topic.group == "rules"
    assert (
        "A player cannot pass unless every one of their strategy cards is exhausted"
        in topic.markdown
    )
    assert "src:" not in topic.markdown
    assert "Open questions" not in topic.markdown
    assert {mark.heading for mark in topic.pax_headings} == {
        "3 Action Phase",
        "5 Active System",
        "8 Agenda Phase",
        "73 Relics",
        "81 Status Phase",
        "84 Strategy Phase",
        "Agenda Phase (FAQ)",
    }


def test_pax_only_component_topic_is_readable_and_grouped() -> None:
    """`C_leaders` has no dump counterpart: its title drops the internal `PAX 1.0` marker."""
    topic = rules_content.load_topic(RULES_DIR, "C_leaders", pax_dir=PAX_DIR)

    assert topic.title == "Leaders"
    assert topic.group == "components"
    assert topic.markdown.startswith("# Leaders\n")


@pytest.mark.parametrize("version", ["1.0", "1.1"])
def test_pax_only_topic_drops_any_pax_version_prefix(tmp_path: Path, version: str) -> None:
    """The prefix marker is any PAX version (e.g. `PAX 1.1 `), not only 1.0."""
    dump = tmp_path / "dump"
    pax = tmp_path / "pax"
    dump.mkdir()
    pax.mkdir()
    (pax / "C_leaders.md").write_text(
        f"# PAX {version} Leaders\n\n"
        "## A Leader\n\n"
        "- [A] A settled ruling.\n"
        "  src: card leaders/absol_dominusorb\n",
        encoding="utf-8",
    )

    topic = rules_content.load_topic(dump, "C_leaders", pax_dir=pax)

    assert topic.title == "Leaders"
    assert topic.markdown.startswith("# Leaders\n")


def test_pax_only_topic_drops_the_internal_preamble() -> None:
    topic = rules_content.load_topic(RULES_DIR, "R_absol_rules", pax_dir=PAX_DIR)

    assert "docs/rules_pax/SOURCE_absol_faq.md" not in topic.markdown
    assert "assets/config/pax.json" not in topic.markdown


# --- Index ----------------------------------------------------------------


def test_index_is_the_dump_index_without_pax() -> None:
    groups = rules_content.load_index(RULES_DIR)
    slugs = [entry.slug for group in groups for entry in group.entries]

    assert "R_absol_rules" not in slugs
    assert [group.group for group in groups] == ["rules", "factions", "components"]


def test_index_adds_pax_only_topics_in_a_pax_game() -> None:
    """Every PAX file without a dump counterpart gets an index entry, and nothing else."""
    official = {
        entry.slug for group in rules_content.load_index(RULES_DIR) for entry in group.entries
    }
    pax = {
        entry.slug
        for group in rules_content.load_index(RULES_DIR, pax_dir=PAX_DIR)
        for entry in group.entries
    }

    # Derived from the corpus, so a new PAX-only rulings file never needs a test edit.
    assert pax - official == set(rules_content.list_pax_topic_slugs(PAX_DIR)) - official


def test_pax_only_topics_land_in_the_group_of_their_prefix() -> None:
    """No separate PAX group: every PAX topic sits with the official topics of its kind."""
    groups = rules_content.load_index(RULES_DIR, pax_dir=PAX_DIR)
    by_slug = {
        entry.slug: group.group for group in groups for entry in group.entries
    }

    for slug in rules_content.list_pax_topic_slugs(PAX_DIR):
        assert by_slug[slug] == rules_content.group_of(slug), slug

    # The two topics without an official counterpart: a component and a rules topic.
    assert by_slug["C_leaders"] == "components"
    assert by_slug["R_absol_rules"] == "rules"


def test_index_has_no_separate_pax_group() -> None:
    groups = rules_content.load_index(RULES_DIR, pax_dir=PAX_DIR)

    assert [group.group for group in groups] == ["rules", "factions", "components"]
    assert all("pax" not in group.group.lower() for group in groups)
    assert all("pax" not in group.label.lower() for group in groups)


def test_pax_only_index_entries_are_readable_and_marked() -> None:
    groups = rules_content.load_index(RULES_DIR, pax_dir=PAX_DIR)
    by_slug = {entry.slug: entry for group in groups for entry in group.entries}

    assert by_slug["C_leaders"].title == "Leaders"
    assert by_slug["C_leaders"].pax_only is True
    assert by_slug["R_absol_rules"].title == "Absol rule changes and agenda-phase rulings"
    assert by_slug["R_absol_rules"].pax_only is True
    # A topic PAX only overlays stays one unmarked dump entry.
    assert by_slug["C_relics"].title == "Relics"
    assert by_slug["C_relics"].pax_only is False


def test_index_keeps_dump_titles_for_shared_topics() -> None:
    groups = rules_content.load_index(RULES_DIR, pax_dir=PAX_DIR)
    titles = {
        entry.slug: entry.title for group in groups for entry in group.entries
    }

    assert titles["C_relics"] == "Relics"  # not "PAX 1.0 Relics"


def test_index_entries_stay_sorted_by_slug() -> None:
    for group in rules_content.load_index(RULES_DIR, pax_dir=PAX_DIR):
        slugs = [entry.slug for entry in group.entries]
        assert slugs == sorted(slugs)


# --- Slug validation ------------------------------------------------------


@pytest.mark.parametrize("slug", ["..", "../C_relics", "C_relics/../../secret", "nope"])
def test_unknown_and_traversing_slugs_are_rejected_in_a_pax_game(slug: str) -> None:
    with pytest.raises(FileNotFoundError):
        rules_content.load_topic(RULES_DIR, slug, pax_dir=PAX_DIR)
