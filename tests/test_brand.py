"""The shared brand layer: build keeps the site's own CSS, check catches drift and wrong schemes."""

import pytest

from exploring_toolkit.brand import build as brand
from exploring_toolkit.brand.build import MARKER, main, render, scheme_of

SITE_CSS = MARKER + " (preserved per site)\n   === */\n.site-only { color: red; }\n"


def make_site(tmp_path, site_id, scheme, head="old layer\n"):
    (tmp_path / "docs/stylesheets").mkdir(parents=True)
    (tmp_path / "docs/stylesheets/extra.css").write_text(head + SITE_CSS)
    (tmp_path / "network.toml").write_text(f'id = "{site_id}"\n')
    (tmp_path / "mkdocs.yaml").write_text(
        f"theme:\n  name: material\n  palette:\n    scheme: {scheme}   # note\n    primary: custom\n")
    return tmp_path


def test_render_replaces_only_the_head():
    out = render("anything\nat all\n" + SITE_CSS, "LAYER\n")
    assert out == "LAYER\n" + SITE_CSS


def test_render_needs_exactly_one_marker():
    with pytest.raises(ValueError):
        render("no marker here", "LAYER\n")
    with pytest.raises(ValueError):
        render(SITE_CSS + SITE_CSS, "LAYER\n")


def test_scheme_is_read_from_the_palette_block():
    assert scheme_of("theme:\n  palette:\n    scheme: slate\n    primary: black\n") == "slate"
    assert scheme_of("theme:\n  palette:\n    primary: custom\n    scheme: default\n") == "default"
    assert scheme_of("theme:\n  name: material\n") is None


def test_build_then_check_round_trips(tmp_path, capsys):
    site = make_site(tmp_path, "radio", "default")
    assert main(["check", str(site)]) == 1          # old layer is stale
    assert main(["build", str(site)]) == 0
    text = (site / "docs/stylesheets/extra.css").read_text()
    assert text.startswith(brand.LAYER.read_text()) and text.endswith(SITE_CSS)
    assert main(["check", str(site)]) == 0


def test_dry_run_writes_nothing(tmp_path):
    site = make_site(tmp_path, "radio", "default")
    before = (site / "docs/stylesheets/extra.css").read_text()
    assert main(["build", str(site), "--dry-run"]) == 0
    assert (site / "docs/stylesheets/extra.css").read_text() == before


@pytest.mark.parametrize("site_id,scheme,ok", [
    ("radio", "default", True), ("radio", "slate", False),
    ("kubernetes", "slate", True), ("kubernetes", "default", False),
])
def test_check_holds_each_track_to_its_scheme(tmp_path, site_id, scheme, ok):
    site = make_site(tmp_path, site_id, scheme, head=brand.LAYER.read_text())
    assert main(["check", str(site)]) == (0 if ok else 1)


def test_layer_styles_both_schemes():
    layer = brand.LAYER.read_text()
    assert MARKER not in layer
    assert '[data-md-color-scheme="slate"]' in layer and '[data-md-color-scheme="default"]' in layer
