"""What a card source writes: an Article (or Lesson) and the Cards it yields.

A site keeps one card source per article in its cards directory
(``anki/articles/<slug>.py`` by default)::

    from exploring_toolkit.anki import Article, Card, variants

    ARTICLE = Article(
        slug="ohms_law",                # the article's file name without .md
        title="Ohm's Law and Power",     # frozen once published: part of the deck name
        topic="Circuit Foundations",     # one of the site's topics in anki/site.toml
        summary="Ohm's law in each direction, power, and ...",  # one line for the page
        status="draft",                  # "published" ships the .apkg and the page block
    )

    def cards():
        yield Card("ohms-law-what", "What does Ohm's law say?", "V = I × R ...")
        yield from variants("find-current", 30, make_current_problem)

Identity rules (break one and re-imports duplicate cards or lose review history):

- A card's GUID comes from (site namespace, article slug, card key). Never rename a
  slug or a key once published; fix the card's text instead, which updates in place.
- A deck's name is "<Site>::<topic>::<title>". Anki matches decks by name, so a
  published topic or title is frozen here even if the article's H1 changes later.
- Generated variants are seeded from (skill, attempt), so a rebuild produces the same
  problems. Raising n adds cards; lowering it orphans old ones, so only ever raise it.
"""

import hashlib
import random
from dataclasses import dataclass, field

STATUSES = ("draft", "published")
KINDS = ("Concept", "Problem")


@dataclass(frozen=True)
class Article:
    slug: str
    title: str
    topic: str
    status: str = "draft"
    summary: str = ""  # one line on what the cards cover; shown in the page block


# exploring_math calls its articles lessons; same thing.
Lesson = Article


@dataclass(frozen=True)
class Card:
    key: str  # stable within the article; part of the GUID
    front: str  # HTML; math as \( inline \) or \[ display \], which Anki renders
    back: str
    kind: str = "Concept"  # "Concept" (recall, the why) or "Problem" (work it on paper)
    tags: tuple = field(default_factory=tuple)


def stable_id(*parts):
    """A deterministic ID above 2**30 for genanki decks, from a name."""
    digest = hashlib.sha256("/".join(parts).encode()).hexdigest()
    return (1 << 30) + int(digest[:7], 16)


def variants(skill, n, make):
    """Yield n Problem cards for one skill, each from its own seeded RNG.

    make(rng) returns (front, back). Pick the answer first, build the problem from
    it, check the answer independently, and put a full worked solution on the back.
    A duplicate front is retried with the next seed, so n distinct problems come out.
    """
    seen = set()
    i = attempt = 0
    while i < n:
        rng = random.Random(f"{skill}/{attempt}")
        attempt += 1
        if attempt > n * 50:
            raise ValueError(f"{skill}: could only make {i} distinct problems")
        front, back = make(rng)
        if front in seen:
            continue
        seen.add(front)
        yield Card(f"{skill}-{i:03d}", front, back, kind="Problem", tags=(skill,))
        i += 1
