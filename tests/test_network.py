"""The network registry and the generated section."""

import pytest

from exploring_toolkit.network.build import Site, load_registry, main, render

SITES = [
    Site("a", "Exploring A", "https://a.example", "platform", "about A"),
    Site("b", "Exploring B", "https://b.example", "platform", "about B"),
    Site("c", "Exploring C", "https://c.example", "platform", "about C"),
    Site("m", "Exploring M", "https://m.example", "maker", "about M"),
    Site("n", "Exploring N", "https://n.example", "maker", "about N"),
]


def test_lists_own_track_then_one_line():
    text = render("a", {"c": "why A links C"}, SITES)
    assert "one of three platform engineering sites" in text
    assert "- [Exploring B](https://b.example): about B\n" in text
    assert "- [Exploring C](https://c.example): why A links C\n" in text
    assert "Exploring A](" not in text
    assert text.rstrip().endswith(
        "the maker sites: [Exploring M](https://m.example) and [Exploring N](https://n.example).")


def test_same_track_sites_list_the_same_siblings():
    def names(site):
        return [l.split("]")[0] for l in render(site, {}, SITES).splitlines() if l.startswith("- [")]
    assert set(names("a")) | {"- [Exploring A"} == set(names("b")) | {"- [Exploring B"}


def test_rejects_unknown_ids():
    with pytest.raises(ValueError):
        render("zz", {}, SITES)
    with pytest.raises(ValueError):
        render("a", {"zz": "x"}, SITES)
    with pytest.raises(ValueError):
        render("a", {"a": "self"}, SITES)


def test_registry_is_valid():
    sites = load_registry()
    assert {s.track for s in sites} == {"platform", "maker"}
    assert all(s.url.startswith("https://") and not s.url.endswith("/") for s in sites)


def test_build_then_check(tmp_path, capsys):
    (tmp_path / "network.toml").write_text('id = "radio"\n')
    assert main(["check", str(tmp_path)]) == 1
    assert main(["build", str(tmp_path), "--dry-run"]) == 0
    assert not (tmp_path / "snippets").exists()
    assert main(["build", str(tmp_path)]) == 0
    assert main(["check", str(tmp_path)]) == 0
    (tmp_path / "snippets/network.md").write_text("stale\n")
    assert main(["check", str(tmp_path)]) == 1
