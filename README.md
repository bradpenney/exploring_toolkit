# exploring_toolkit

Shared tooling for the exploring_* sites. One repo, one version: a site pins a
release tag, so "toolkit v0.1.0" means the same tools everywhere.

Today it holds the **flashcard builder** (`exploring_toolkit/anki`), the **network registry** (`exploring_toolkit/network`), the **cross-site link check** (`exploring_toolkit/links`) and the **brand layer** (`exploring_toolkit/brand`). The plan is
to move the other shared pieces in one at a time, each checked against what the
sites already render: the 3D figure kit (`style3d.py`, with `relight.py` for the
maker track), the transit maps and the schemdraw style.

## Using it from a site

A site pins a release tag in an optional `anki` group, so every machine and CI
get the same version from GitHub:

```toml
[tool.poetry.group.anki]
optional = true

[tool.poetry.group.anki.dependencies]
exploring-toolkit = { git = "https://github.com/bradpenney/exploring_toolkit.git", tag = "v0.1.0" }
```

Then, from the site's directory: `poetry install --with anki` and
`poetry run exploring-toolkit anki build .`. The site's CI runs
`poetry run exploring-toolkit anki check .` before deploying.

**Releasing a change:** commit here, tag the next version (`git tag -s v0.1.1`),
push the tag, then bump `tag` in each site's `pyproject.toml` and run
`poetry lock`. While developing, try an unreleased change in one site with
`poetry run pip install -e ../exploring_toolkit`, and reinstall the pinned
version (`poetry install --with anki`) before committing the site.

## The network section

`exploring_toolkit/network/sites.toml` is the one list of live exploring_* sites,
each with a `track`: `platform` or `maker` (Brad, 2026-12-21). Every site's
"Part of the BradPenney.io Network" section is generated from it, so a new site
appears everywhere by adding one entry here and regenerating.

A site names itself in `network.toml`, and may say why it links each sibling on
its own track (siblings without a reason get the registry's blurb):

```toml
id = "linux"

[reasons]
containers = "namespaces and cgroups one layer up, packaged as a container"
```

```bash
poetry run exploring-toolkit network build <site> --dry-run   # print, write nothing
poetry run exploring-toolkit network build <site>             # writes snippets/network.md
poetry run exploring-toolkit network check <site>             # read-only; exit 1 if stale
poetry run exploring-toolkit network list
```

The section lists every other site on the reader's track, in registry order,
then one "Also on the network" line naming the other track. The home page keeps
its heading and any prose of its own, and includes the list with one line:

```markdown
--8<-- "snippets/network.md"
```

The snippet is committed, so a site's build never needs the toolkit or another
site to be reachable. After a registry change, regenerate every site.

## The brand layer

Every site's `docs/stylesheets/extra.css` opens with the same brand layer, then a
`SITE-SPECIFIC FUNCTIONAL CSS` marker and the site's own rules. The layer lives
here as `exploring_toolkit/brand/brand.css`; `build` rewrites everything above the
marker and never touches what is below it:

```bash
poetry run exploring-toolkit brand build <site> --dry-run   # report, write nothing
poetry run exploring-toolkit brand build <site>             # rewrites the layer
poetry run exploring-toolkit brand check <site>             # read-only; exit 1 if stale
```

The layer styles both tracks, keyed by Material's colour scheme: platform sites
are dark (`scheme: slate`), maker sites light on warm paper (`scheme: default`,
`primary: custom`, `accent: custom`). `check` also reads the site's track from the
registry and fails if `mkdocs.yaml` uses the other track's scheme. Change the look
by editing `brand.css`, releasing, and running `build` on every site: three
hand-kept copies of the layer had drifted apart before this existed.

## Checking links between sites

`mkdocs build --strict` checks links inside one site. Links from one site to
another are checked by `links check`, run on the built output before deploying:

```bash
poetry run mkdocs build --strict
poetry run exploring-toolkit links check site
```

It fetches every page the site links to on another `*.bradpenney.io` site and
fails on a 404, a 410, or a `#fragment` the target page doesn't have. Links to
the site's own host are skipped, since its new pages aren't live until the
deploy. A timeout or server error that survives two retries is reported as a
warning and doesn't fail the build, so one site's outage can't block another
site's deploy.

## Flashcards

Every article can carry its own small Anki deck. A reader adds an article's cards
when they finish it, so their deck grows article by article. There is
deliberately **no all-in-one deck** (Brad, 2026-12-05). Exam-bank decks, such as
radio's ISED question bank, are a different job and are built separately.

A site opts in with `anki/site.toml` and one card source per article in
`anki/articles/<slug>.py`:

```python
from exploring_toolkit.anki import Article, Card, close, si, variants

ARTICLE = Article(slug="ohms_law", title="Ohm's Law and Power",
                  topic="Circuit Foundations", summary="...", status="published")

def make_current(rng):          # answer first, exact numbers, checked a second way
    ...
    return front, back

def cards():
    yield Card("law", "What does Ohm's Law say?", "V = I × R ...")
    yield from variants("find-current", 1, make_current)
```

```bash
poetry run exploring-toolkit anki build . --dry-run   # from the site
poetry run exploring-toolkit anki build .
poetry run exploring-toolkit anki status .            # read-only
poetry run exploring-toolkit anki check .             # read-only; what CI runs
poetry run exploring-toolkit anki selftest            # from this repo
```

For each published article the build writes `docs/downloads/<slug>.apkg` and a
page block, `snippets/anki/<slug>.md`. The article includes the block with one
line after its Quick Recap:

```markdown
--8<-- "snippets/anki/<slug>.md"
```

Drafts build into `anki/out/` (gitignored) and get no block.

### Rules

- **Cards meet the article's bar** and change in the same edit as the article.
- **Every problem answer is computed**, answer first, in exact numbers
  (`fractions.Fraction`), and checked a second way inside its maker.
- **Identity is frozen once a deck ships.** Never change a site's `model_id`,
  `guid_namespace` or `item_label`, a topic name, a published article's `slug`
  or `title`, or a card's `key`. Any of these makes re-imports duplicate cards
  or lose a learner's review history.
- **As few cards as the article's ideas need, usually 10 to 15** (Brad,
  2026-12-05); never more than 20 (`max_cards` in `site.toml`, enforced). One
  concept card per idea worth keeping for months, one problem card per
  calculation the article teaches. Fixed problem cards get memorised, so
  extra copies mostly add reviews.
- **Only raise** a `variants(..., n, ...)` count; never lower it.
- A new site gets a new `model_id` and `guid_namespace`, never a copy of another
  site's.
