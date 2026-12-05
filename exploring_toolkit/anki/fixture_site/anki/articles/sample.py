"""Fixture card source: one concept card and a generated problem skill."""

from exploring_toolkit.anki import Article, Card, variants

ARTICLE = Article(
    slug="sample",
    title="Sample Article",
    topic="Basics",
    summary="A fixture: one concept card and five doubling problems.",
    status="published",
)


def make_double(rng):
    answer = rng.randint(2, 50) * 2  # answer first
    half = answer // 2
    assert half * 2 == answer
    return f"What is {half} × 2?", f"{half} × 2 = <b>{answer}</b>"


def cards():
    yield Card("why", "Why does doubling a number add one bit?", "Shifting left by one place multiplies by two.")
    yield from variants("double", 5, make_double)
