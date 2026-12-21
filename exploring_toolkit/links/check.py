"""Check the links one built site makes to the rest of the network.

    exploring-toolkit links check <built-site-dir> [--domain bradpenney.io]
                                  [--retries 2] [--timeout 20]

Run it on `mkdocs build` output, before deploying. It collects every <a href>
whose host ends in the domain, skips the site's own host (its new pages are
not live yet; `mkdocs build --strict` checks those), fetches each target page
once, and checks that every #fragment names an id on it.

Exit 1 on a broken link: a 404 or 410, or a fragment the target page lacks.
A timeout, connection error or 5xx that survives the retries is a warning,
not a failure, so one site's outage cannot block another site's deploy.
"""

import argparse
import collections
import html.parser
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BROKEN = {404, 410}


class Page(html.parser.HTMLParser):
    """The hrefs and ids in one HTML document."""

    def __init__(self, text=""):
        super().__init__()
        self.hrefs, self.ids = [], set()
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])


def own_host(site_dir):
    sitemap = Path(site_dir) / "sitemap.xml"
    if sitemap.is_file():
        m = re.search(r"<loc>\s*(https?://[^<\s]+)", sitemap.read_text())
        if m:
            return urllib.parse.urlsplit(m.group(1)).hostname
    return None


def collect(site_dir, domain, skip_host):
    """{target page url: {(source page, fragment)}} for links into the domain."""
    links = collections.defaultdict(set)
    root = Path(site_dir)
    for page in sorted(root.rglob("*.html")):
        for href in Page(page.read_text(errors="replace")).hrefs:
            u = urllib.parse.urlsplit(href)
            host = u.hostname or ""
            if u.scheme not in ("http", "https") or host == skip_host:
                continue
            if host == domain or host.endswith("." + domain):
                base = urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, u.query, ""))
                links[base].add((str(page.relative_to(root)), urllib.parse.unquote(u.fragment)))
    return links


def fetch(url, retries, timeout):
    """(status, body); status is an int, or a string describing a network error."""
    status = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "exploring-toolkit-links"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode(errors="replace")
        except urllib.error.HTTPError as e:
            status = e.code
            if e.code < 500:
                return status, ""
        except Exception as e:  # timeouts, DNS, resets
            status = f"{type(e).__name__}: {e}"
        if attempt < retries:
            time.sleep(2 ** attempt)
    return status, ""


def check(links, retries=2, timeout=20, fetcher=fetch):
    """(errors, warnings): lists of printable lines."""
    errors, warnings = [], []
    for url in sorted(links):
        status, body = fetcher(url, retries, timeout)
        sources = sorted(links[url])
        if status in BROKEN:
            errors += [f"{status} {url}  <- {src}" for src, _ in sources]
            continue
        if status != 200:
            warnings.append(f"unchecked ({status}) {url}  <- {sources[0][0]}")
            continue
        ids = Page(body).ids
        errors += [f"missing #{frag} on {url}  <- {src}"
                   for src, frag in sources if frag and frag not in ids]
    return errors, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(prog="exploring-toolkit links",
                                     description="Check a built site's links to the rest of the network.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check one built site (read-only)")
    c.add_argument("site_dir", type=Path, help="mkdocs build output, e.g. site")
    c.add_argument("--domain", default="bradpenney.io")
    c.add_argument("--retries", type=int, default=2)
    c.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args(argv)

    if not (args.site_dir / "index.html").is_file():
        print(f"{args.site_dir} has no index.html: run mkdocs build first", file=sys.stderr)
        return 2
    links = collect(args.site_dir, args.domain, own_host(args.site_dir))
    errors, warnings = check(links, args.retries, args.timeout)
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    total = sum(len(v) for v in links.values())
    print(f"{total} links to {len(links)} pages: {len(errors)} broken, {len(warnings)} unchecked")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
