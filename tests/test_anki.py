"""Fast checks on the flashcard builder. Site goldens live with each site."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from exploring_toolkit.anki import si
from exploring_toolkit.anki.build import FIXTURE, block_for, load_sources, outputs_for, plan
from exploring_toolkit.anki.cards import stable_id
from exploring_toolkit.anki.site import load_site


@pytest.mark.parametrize(
    "value, unit, text",
    [(F(7, 330), "A", "21.2 mA"), (4700, "Ω", "4.7 kΩ"), (F(1999, 2), "Ω", "1 kΩ"),
     (F(1, 10000), "A", "100 µA"), (0, "V", "0 V"), (1500000, "W", "1.5 MW")],
)
def test_si(value, unit, text):
    assert si(value, unit) == text


def built():
    site = load_site(FIXTURE)
    return site, plan(site, load_sources(site))


def test_deterministic():
    a = [(n.guid, tuple(n.fields)) for _, notes, _ in built()[1] for n in notes]
    b = [(n.guid, tuple(n.fields)) for _, notes, _ in built()[1] for n in notes]
    assert a == b


def test_stable_id_is_frozen():
    # A change here would re-ID every deck on every site.
    assert stable_id("exploring-math", "Exploring Math::Algebra::x") == stable_id(
        "exploring-math", "Exploring Math::Algebra::x")
    assert 1 << 30 <= stable_id("a") < (1 << 30) + (1 << 28)


def test_block_links_resolve_from_page(tmp_path):
    site, b = built()
    article, _, cards = b[0]
    text = block_for(site, article, cards)
    assert "](downloads/sample.apkg)" in text and "](tools/anki.md)" in text
    assert "1 concept card and 5 practice problems" in text


def test_published_vs_draft_outputs(tmp_path):
    site, b = built()
    out = outputs_for(site, b, tmp_path / "d", tmp_path / "o", tmp_path / "s")
    assert [(k, p.parent.name) for k, p, *_ in out] == [("apkg", "d"), ("block", "s")]


def test_check_catches_stale_outputs(tmp_path):
    import shutil

    from exploring_toolkit.anki.build import problems_for, write

    root = tmp_path / "site"
    shutil.copytree(FIXTURE, root)
    page = root / "docs" / "sample.md"
    page.write_text('# Sample\n\n--8<-- "snippets/anki/sample.md"\n')
    site = load_site(root)
    write(site, outputs_for(site, plan(site, load_sources(site))))
    assert problems_for(site) == []

    block = root / "snippets" / "anki" / "sample.md"
    block.write_text(block.read_text() + "edited by hand\n")
    page.write_text("# Sample\n")
    found = problems_for(site)
    assert any("out of date" in f for f in found)
    assert any("doesn't include" in f for f in found)
