"""Build a site's per-article Anki decks and the page blocks that link them.

    exploring-toolkit anki build  <site>            write decks and page blocks
    exploring-toolkit anki build  <site> --dry-run  list what would be written
    exploring-toolkit anki status <site>            which articles have decks, and which pages include them
    exploring-toolkit anki selftest                 determinism check on the bundled fixture site

For each card source <site>/<cards_dir>/<slug>.py:

    published -> <downloads_dir>/<slug>.apkg and <snippet_dir>/<slug>.md
    draft     -> <draft_dir>/<slug>.apkg (gitignored, never deployed)

There is deliberately no all-in-one deck (Brad, 2026-12-05): a reader's deck grows
article by article as they read. Re-importing any deck updates cards in place and
keeps review history, because GUIDs, the note type ID, and deck names never change.

An article page shows its block with one line after its Quick Recap:

    --8<-- "snippets/anki/<slug>.md"
"""

import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path

import genanki

from .cards import KINDS, STATUSES, Article, Card, stable_id
from .site import load_site

CSS = """
.card { font-family: "IBM Plex Sans", -apple-system, "Segoe UI", sans-serif; font-size: 20px;
        line-height: 1.5; text-align: left; color: #1a202c; background: #fdfcf8; max-width: 720px;
        margin: 0 auto; padding: 4px 8px; }
.nightMode.card, .night_mode .card { color: #e6e6e6; background: #1a1a1a; }
.chip { display: inline-block; font-size: 13px; padding: 2px 8px; border-radius: 10px;
        background: #f59e0b; color: #1a1a1a; font-weight: 600; margin: 0 6px 10px 0; }
.chip.problem { background: #2f855a; color: #fff; }
.lesson { font-size: 13px; color: #718096; }
.front { margin: 6px 0 14px; }
.paper { font-size: 14px; color: #718096; font-style: italic; }
.back { margin-top: 14px; padding: 10px 12px; border-left: 4px solid #2f855a;
        background: rgba(47, 133, 90, 0.12); border-radius: 4px; }
.source { margin-top: 18px; font-size: 12px; }
.source a { color: #b7791f; }
"""


def model_for(site):
    label = site.item_label
    front = (
        '<span class="chip">{{Topic}}</span>{{#Problem}}<span class="chip problem">Problem</span>'
        "{{/Problem}}<span class=\"lesson\">{{" + label + "}}</span>\n"
        '<div class="front">{{Front}}</div>\n'
        '{{#Problem}}<div class="paper">Work it on paper before you flip.</div>{{/Problem}}'
    )
    back = (
        "{{FrontSide}}\n"
        '<div class="back">{{Back}}</div>\n'
        '<div class="source"><a href="{{Source}}">{{' + label + "}} on " + site.name + "</a></div>"
    )
    return genanki.Model(
        site.model_id,
        site.name,
        fields=[{"name": n} for n in ("Key", "Topic", label, "Front", "Back", "Problem", "Source")],
        templates=[{"name": "Front → Back", "qfmt": front, "afmt": back}],
        css=CSS,
        sort_field_index=0,
    )


# ---------------------------------------------------------------- loading

def load_sources(site):
    """[(article, [cards], path)] for every card source; files starting with _ are skipped."""
    paths = [p for p in sorted(site.path(site.cards_dir).glob("*.py")) if not p.name.startswith("_")]
    out = []
    for path in paths:
        spec = importlib.util.spec_from_file_location(f"cards_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        article = getattr(mod, "ARTICLE", None) or getattr(mod, "LESSON", None)
        check_article(site, article, path)
        out.append((article, list(mod.cards()), path))
    return out


def check_article(site, article, path):
    if not isinstance(article, Article):
        raise TypeError(f"{path.name}: ARTICLE must be an exploring_toolkit.anki.Article")
    if article.topic not in site.topics:
        raise ValueError(f"{path.name}: topic {article.topic!r} isn't in site.toml topics")
    if article.status not in STATUSES:
        raise ValueError(f"{path.name}: status must be one of {STATUSES}")
    if not path.name.startswith("_") and path.stem != article.slug:
        raise ValueError(f"{path.name}: file name must match slug {article.slug!r}")


# ---------------------------------------------------------------- notes and decks

def tag_safe(s):
    return s.replace(" & ", "_and_").replace(" ", "_")


def notes_for(site, model, article, cards):
    keys, fronts, notes = set(), set(), []
    for card in cards:
        if not isinstance(card, Card):
            raise TypeError(f"{article.slug}: cards() must yield exploring_toolkit.anki.Card")
        if card.kind not in KINDS:
            raise ValueError(f"{article.slug}/{card.key}: kind must be one of {KINDS}")
        if card.key in keys:
            raise ValueError(f"{article.slug}: duplicate card key {card.key!r}")
        if card.front in fronts:
            raise ValueError(f"{article.slug}: duplicate front on {card.key!r}")
        keys.add(card.key)
        fronts.add(card.front)
        p = site.tag_prefix
        notes.append(
            genanki.Note(
                model=model,
                fields=[
                    f"{article.slug}/{card.key}",
                    article.topic,
                    article.title,
                    card.front,
                    card.back,
                    "y" if card.kind == "Problem" else "",
                    site.article_url(article.slug),
                ],
                guid=genanki.guid_for(site.guid_namespace, article.slug, card.key),
                tags=[
                    f"{p}::{tag_safe(article.topic)}::{article.slug}",
                    f"{p}::kind::{card.kind}",
                    *(f"{p}::skill::{t}" for t in card.tags),
                ],
            )
        )
    if not notes:
        raise ValueError(f"{article.slug}: no cards")
    if site.max_cards and len(notes) > site.max_cards:
        raise ValueError(
            f"{article.slug}: {len(notes)} cards, over the site's max_cards of {site.max_cards}. "
            "Keep the cards that matter most; a reader adds every article's deck."
        )
    return notes


def deck_for(site, article, notes):
    name = site.deck_name(article)
    deck = genanki.Deck(stable_id(site.guid_namespace, name), name)
    deck.description = (
        f'Cards for <a href="{site.article_url(article.slug)}">{article.title}</a> on '
        f"{site.name} ({site.host}). Free for non-commercial use."
    )
    for note in notes:
        deck.add_note(note)
    return deck


def plan(site, sources):
    """[(article, notes, cards)], checking GUIDs are unique across the whole site."""
    model = model_for(site)
    seen, built = {}, []
    for article, cards, _ in sources:
        notes = notes_for(site, model, article, cards)
        for n in notes:
            if n.guid in seen:
                raise ValueError(f"GUID clash: {article.slug} and {seen[n.guid]}")
            seen[n.guid] = article.slug
        built.append((article, notes, cards))
    return built


# ---------------------------------------------------------------- page block

def find_page(site, slug):
    hits = sorted(site.path(site.docs_dir).rglob(f"{slug}.md"))
    if len(hits) != 1:
        raise FileNotFoundError(f"{slug}: expected one docs page named {slug}.md, found {len(hits)}")
    return hits[0]


def rel_from(site, page, target):
    """A link from a docs page to a docs-relative target, the way MkDocs resolves it."""
    depth = len(page.relative_to(site.path(site.docs_dir)).parts) - 1
    return "../" * depth + target


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def block_for(site, article, cards):
    page = find_page(site, article.slug)
    concept = sum(c.kind == "Concept" for c in cards)
    problem = len(cards) - concept
    parts = []
    if concept:
        parts.append(plural(concept, "concept card"))
    if problem:
        parts.append(plural(problem, "practice problem"))
    mix = " and ".join(parts)
    apkg = rel_from(site, page, f"{Path(site.downloads_dir).relative_to(site.docs_dir)}/{article.slug}.apkg")
    guide = rel_from(site, page, site.guide_page)
    return f"""<!-- Generated by exploring-toolkit from {site.cards_dir}/{article.slug}.py. Edit the card source, not this file. -->
## Flashcards

<div class="anki-block" markdown>

{article.summary}

[:material-cards-outline: Add {plural(len(cards), "card")} to Anki]({apkg}){{ .md-button .md-button--primary download }}

{mix.capitalize()}. They join your *{site.name}* deck under *{article.topic}*, beside the cards from any other article you've added. [How the flashcards work]({guide})

</div>
"""


# ---------------------------------------------------------------- outputs

def outputs_for(site, built, downloads=None, drafts=None, snippets=None):
    downloads = downloads or site.path(site.downloads_dir)
    drafts = drafts or site.path(site.draft_dir)
    snippets = snippets if snippets is not None else (
        site.path(site.snippet_dir) if site.snippet_dir else None
    )
    out = []
    for article, notes, cards in built:
        if article.status == "published":
            out.append(("apkg", downloads / f"{article.slug}.apkg", article, notes))
            if snippets is not None:
                out.append(("block", snippets / f"{article.slug}.md", article, cards))
        else:
            out.append(("apkg", drafts / f"{article.slug}.apkg", article, notes))
    return out


def write(site, outputs):
    for kind, path, article, payload in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        if kind == "apkg":
            genanki.Package([deck_for(site, article, payload)]).write_to_file(str(path))
        else:
            path.write_text(block_for(site, article, payload))


def describe(site, outputs, verb):
    for kind, path, article, payload in outputs:
        rel = path.relative_to(site.root) if site.root in path.parents else path
        what = f"{len(payload)} cards" if kind == "apkg" else "page block"
        print(f"{verb} {rel}: {what} ({article.status})")
    if not outputs:
        print("no card sources yet: nothing to build")


# ---------------------------------------------------------------- commands

def cmd_build(args):
    site = load_site(args.site)
    built = plan(site, load_sources(site))
    outputs = outputs_for(site, built)
    if args.dry_run:
        for kind, _, article, payload in outputs:  # render blocks so errors surface
            if kind == "block":
                block_for(site, article, payload)
        describe(site, outputs, "would write")
        return
    write(site, outputs)
    describe(site, outputs, "wrote")


def cmd_status(args):
    site = load_site(args.site)
    sources = {a.slug: a for a, _, _ in load_sources(site)}
    line = lambda slug: f'--8<-- "{site.snippet_dir}/{slug}.md"'
    docs = site.path(site.docs_dir)
    rows = []
    for page in sorted(docs.rglob("*.md")):
        slug = page.stem
        text = page.read_text()
        a = sources.get(slug)
        included = site.snippet_dir and line(slug) in text
        state = a.status if a else "-"
        flag = ""
        if a and a.status == "published" and site.snippet_dir and not included:
            flag = "  <- published deck, page doesn't include its block"
        if included and not (a and a.status == "published"):
            flag = "  <- page includes a block that won't exist"
        rows.append((str(page.relative_to(docs)), state, "yes" if included else "no", flag))
    print(f"{'page':48} {'deck':10} block")
    for r in rows:
        print(f"{r[0]:48} {r[1]:10} {r[2]}{r[3]}")
    have = sum(1 for r in rows if r[1] == "published")
    print(f"\n{have} of {len(rows)} pages have a published deck")


def apkg_contents(path):
    """(deck names, sorted [(guid, fields, tags)]) read from a built .apkg.

    An .apkg differs byte for byte on every build (it holds timestamps), so CI
    compares what's inside it instead.
    """
    import json
    import sqlite3
    import zipfile

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(path) as z:
            z.extract("collection.anki2", tmp)
        con = sqlite3.connect(Path(tmp) / "collection.anki2")
        try:
            decks = json.loads(con.execute("select decks from col").fetchone()[0])
            names = sorted(d["name"] for d in decks.values() if d["name"] != "Default")
            notes = sorted(
                (g, tuple(f.split("\x1f")), tuple(sorted(t.split())))
                for g, f, t in con.execute("select guid, flds, tags from notes")
            )
        finally:
            con.close()
    return names, notes


def problems_for(site):
    """Every way the committed decks, blocks, and pages disagree with the card sources."""
    found = []
    built = plan(site, load_sources(site))
    for kind, path, article, payload in outputs_for(site, built):
        rel = path.relative_to(site.root)
        if article.status != "published":
            continue
        if not path.exists():
            found.append(f"{rel}: missing; run the build")
        elif kind == "block":
            if path.read_text() != block_for(site, article, payload):
                found.append(f"{rel}: out of date; run the build")
        else:
            want = ([site.deck_name(article)],
                    sorted((n.guid, tuple(n.fields), tuple(sorted(n.tags))) for n in payload))
            if apkg_contents(path) != want:
                found.append(f"{rel}: cards differ from the card source; run the build")
        if kind == "block":
            page = find_page(site, article.slug)
            if f'--8<-- "{site.snippet_dir}/{article.slug}.md"' not in page.read_text():
                found.append(f"{page.relative_to(site.root)}: doesn't include its flashcards block")
    return found


def cmd_check(args):
    site = load_site(args.site)
    found = problems_for(site)
    for line in found:
        print(f"FAIL {line}")
    if found:
        return 1
    n = len(load_sources(site))
    print(f"check OK: {n} card source{' matches' if n == 1 else 's match'} the committed decks and blocks")
    return 0


FIXTURE = Path(__file__).resolve().parent / "fixture_site"


def cmd_selftest(_args):
    """Build the fixture site twice: GUIDs, fields, and deck IDs must not change."""
    site = load_site(FIXTURE)
    runs = []
    for _ in range(2):
        built = plan(site, load_sources(site))
        runs.append(
            [
                (n.guid, tuple(n.fields), stable_id(site.guid_namespace, site.deck_name(a)))
                for a, notes, _ in built
                for n in notes
            ]
        )
    assert runs[0] == runs[1], "rebuild is not deterministic"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        outputs = outputs_for(site, plan(site, load_sources(site)), tmp / "d", tmp / "o", tmp / "s")
        write(site, outputs)
        describe(site, outputs, "selftest wrote")
    print(f"selftest OK: {len(runs[0])} notes, deterministic across rebuilds")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="exploring-toolkit anki",
        description="Build per-article Anki decks for an exploring_* site. Writes nothing without 'build'.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write each article's .apkg and page block")
    b.add_argument("site", help="path to the site repo (holds anki/site.toml)")
    b.add_argument("--dry-run", action="store_true", help="list what would be written, write nothing")
    b.set_defaults(func=cmd_build)
    s = sub.add_parser("status", help="report which pages have decks and include their blocks (read-only)")
    s.add_argument("site")
    s.set_defaults(func=cmd_status)
    c = sub.add_parser("check", help="fail if committed decks or blocks don't match the card sources (read-only; for CI)")
    c.add_argument("site")
    c.set_defaults(func=cmd_check)
    t = sub.add_parser("selftest", help="check determinism on the bundled fixture site (writes only to a temp dir)")
    t.set_defaults(func=cmd_selftest)
    args = parser.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
