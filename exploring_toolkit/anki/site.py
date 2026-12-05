"""A site's deck settings, read from <site>/anki/site.toml.

Example (exploring_electronics)::

    name = "Exploring Electronics"            # root deck, note type, link text
    url = "https://electronics.bradpenney.io"
    model_id = 1765000001                     # frozen forever
    guid_namespace = "exploring-electronics"  # frozen forever
    tag_prefix = "ExploringElectronics"
    topics = ["Circuit Foundations", "Components", ...]   # frozen once a deck ships
    # optional, with defaults:
    cards_dir = "anki/articles"
    item_label = "Article"                    # the note field naming the article
    downloads_dir = "docs/downloads"
    draft_dir = "anki/out"                    # gitignored
    snippet_dir = "snippets/anki"             # "" to skip page blocks (exploring_math)
    guide_page = "tools/anki.md"              # the site's "how the flashcards work" page
    max_cards = 20                            # per article (Brad, 2026-12-05); 0 = no limit
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

REQUIRED = ("name", "url", "model_id", "guid_namespace", "tag_prefix", "topics")


@dataclass(frozen=True)
class Site:
    root: Path
    name: str
    url: str
    model_id: int
    guid_namespace: str
    tag_prefix: str
    topics: tuple
    cards_dir: str = "anki/articles"
    item_label: str = "Article"
    downloads_dir: str = "docs/downloads"
    draft_dir: str = "anki/out"
    snippet_dir: str = "snippets/anki"
    guide_page: str = "tools/anki.md"
    docs_dir: str = "docs"
    max_cards: int = 20

    @property
    def host(self):
        return urlparse(self.url).netloc

    def path(self, rel):
        return self.root / rel

    def article_url(self, slug):
        return f"{self.url.rstrip('/')}/{slug}/"

    def deck_name(self, article):
        return f"{self.name}::{article.topic}::{article.title}"


def load_site(root):
    root = Path(root).resolve()
    cfg_path = root / "anki" / "site.toml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"{cfg_path} not found: is {root} an exploring_* site?")
    cfg = tomllib.loads(cfg_path.read_text())
    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        raise ValueError(f"{cfg_path}: missing {', '.join(missing)}")
    unknown = set(cfg) - (set(Site.__dataclass_fields__) - {"root"})
    if unknown:
        raise ValueError(f"{cfg_path}: unknown keys {', '.join(sorted(unknown))}")
    cfg["topics"] = tuple(cfg["topics"])
    return Site(root=root, **cfg)
