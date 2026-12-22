"""exploring-toolkit: one command for the shared exploring_* tools.

    exploring-toolkit anki build <site> [--dry-run]
    exploring-toolkit anki status <site>
    exploring-toolkit anki check <site>
    exploring-toolkit anki selftest
    exploring-toolkit network build <site> [--dry-run]
    exploring-toolkit network check <site>
    exploring-toolkit network list
    exploring-toolkit links check <built-site-dir>
    exploring-toolkit brand build <site> [--dry-run]
    exploring-toolkit brand check <site>
"""

import sys

TOOLS = {"anki": "exploring_toolkit.anki.build", "network": "exploring_toolkit.network.build",
         "links": "exploring_toolkit.links.check", "brand": "exploring_toolkit.brand.build"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help") or argv[0] not in TOOLS:
        print(__doc__.strip())
        print(f"\ntools: {', '.join(TOOLS)}")
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    import importlib

    return importlib.import_module(TOOLS[argv[0]]).main(argv[1:])


if __name__ == "__main__":
    sys.exit(main())
