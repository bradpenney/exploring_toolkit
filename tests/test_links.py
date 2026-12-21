"""The cross-site link check, with a fake fetcher (no network)."""

from exploring_toolkit.links.check import check, collect, own_host

PAGE = """<html><body>
<a href="https://b.example.io/x/#here">ok</a>
<a href="https://b.example.io/x/#gone">bad anchor</a>
<a href="https://b.example.io/missing/">404</a>
<a href="https://down.example.io/">outage</a>
<a href="https://a.example.io/new/">own host: skipped</a>
<a href="https://elsewhere.org/">other domain: skipped</a>
<a href="../relative/">relative: skipped</a>
</body></html>"""

PAGES = {"https://b.example.io/x/": (200, '<h2 id="here">x</h2>'),
         "https://b.example.io/missing/": (404, ""),
         "https://down.example.io/": ("TimeoutError: timed out", "")}


def site(tmp_path):
    (tmp_path / "index.html").write_text(PAGE)
    (tmp_path / "sitemap.xml").write_text("<urlset><url><loc>https://a.example.io/</loc></url></urlset>")
    return tmp_path


def test_collect_skips_own_host_other_domains_and_relative(tmp_path):
    root = site(tmp_path)
    assert own_host(root) == "a.example.io"
    links = collect(root, "example.io", own_host(root))
    assert set(links) == set(PAGES)


def test_broken_links_fail_and_outages_warn(tmp_path):
    root = site(tmp_path)
    errors, warnings = check(collect(root, "example.io", own_host(root)),
                             fetcher=lambda url, r, t: PAGES[url])
    assert len(errors) == 2
    assert any("missing #gone" in e for e in errors)
    assert any(e.startswith("404 ") for e in errors)
    assert len(warnings) == 1 and "down.example.io" in warnings[0]
