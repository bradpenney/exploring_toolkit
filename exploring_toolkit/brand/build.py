"""The shared brand layer at the head of every site's extra.css.

    exploring-toolkit brand build <site> [--dry-run]
    exploring-toolkit brand check <site>

A site's docs/stylesheets/extra.css is two parts: the brand layer, then a
SITE-SPECIFIC marker and the site's own CSS. `build` replaces everything
above the marker with this package's brand.css and leaves the rest alone.

The layer covers both tracks, keyed by Material's colour scheme, so the site's
mkdocs.yaml must use its track's scheme: platform `slate`, maker `default`.
The track comes from the network registry, through the site's network.toml.

`check` exits 1 when the committed layer differs from brand.css or the scheme
doesn't match the track, so CI catches drift: three copies of the layer had
grown apart before this existed (2026-12-21).
"""

import argparse
import re
import sys
from pathlib import Path

from exploring_toolkit.network.build import load_registry, load_site_config

LAYER = Path(__file__).with_name("brand.css")
STYLESHEET = "docs/stylesheets/extra.css"
MARKER = "/* ==========================================================================\n   SITE-SPECIFIC FUNCTIONAL CSS"
SCHEMES = {"platform": "slate", "maker": "default"}


def render(current, layer):
    """The stylesheet with its head replaced by `layer`; the site's own part is kept."""
    if current.count(MARKER) != 1:
        raise ValueError("extra.css needs exactly one SITE-SPECIFIC FUNCTIONAL CSS marker")
    return layer + current[current.index(MARKER):]


def scheme_of(mkdocs_text):
    """The palette scheme in mkdocs.yaml (read as text: these files carry !!python tags)."""
    m = re.search(r"^\s*palette:\s*\n(?:\s+.*\n)*?\s+scheme:\s*(\w+)", mkdocs_text, re.M)
    return m.group(1) if m else None


def problems(root):
    root = Path(root)
    site_id, _ = load_site_config(root)
    track = {s.id: s.track for s in load_registry()}[site_id]
    out = []
    path = root / STYLESHEET
    current = path.read_text()
    if render(current, LAYER.read_text()) != current:
        out.append(f"{path}: brand layer is stale: run exploring-toolkit brand build")
    mk = root / "mkdocs.yaml"
    scheme = scheme_of(mk.read_text())
    if scheme != SCHEMES[track]:
        out.append(f"{mk}: palette scheme is {scheme!r}; a {track} site uses {SCHEMES[track]!r}")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(prog="exploring-toolkit brand",
                                     description="Write or check a site's shared brand layer.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help=f"rewrite the brand layer at the head of <site>/{STYLESHEET}")
    b.add_argument("site", type=Path)
    b.add_argument("--dry-run", action="store_true", help="report what would change; write nothing")
    c = sub.add_parser("check", help="exit 1 if the layer is stale or the scheme is wrong for the track")
    c.add_argument("site", type=Path)
    args = parser.parse_args(argv)

    if args.cmd == "check":
        found = problems(args.site)
        for p in found:
            print(p, file=sys.stderr)
        if not found:
            print(f"ok {args.site / STYLESHEET}")
        return 1 if found else 0
    path = args.site / STYLESHEET
    current = path.read_text()
    text = render(current, LAYER.read_text())
    if text == current:
        print(f"unchanged {path}")
    elif args.dry_run:
        print(f"would rewrite the brand layer in {path}")
    else:
        path.write_text(text)
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
