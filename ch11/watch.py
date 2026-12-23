"""Yesterday's question again, for everything shipped, plus a check that asking works.

    python watch.py advisories/history/2023-10-03_59513684.json
"""
import sys

from osv import is_affected
from who_is_affected import ask, load

CANARIES = ["pkg:pypi/pillow@9.5.0", "pkg:generic/libwebp@1.3.1"]   # both known to be bad


def seen(record, purl):
    """Does this record report a part that we know is bad?"""
    try:
        return is_affected(record, purl)
    except (KeyError, ValueError):
        return False


def watch(advisory, releases="releases.json"):
    record, alarms = load(advisory), 0
    main = {"sbom": "main.cdx.json"}
    print(f"main      {' '.join(ask(main, record))}")
    for release in load(releases):
        verdict, why = ask(release, record)
        print(f"{release['version']:9} {verdict} {why}")
        alarms += verdict != "not listed"
    for purl in CANARIES:
        found = seen(record, purl)
        print(f"canary    {purl}: {'seen' if found else 'MISSED, so silence means nothing here'}")
        alarms += not found
    return alarms


if __name__ == "__main__":
    sys.exit(1 if watch(sys.argv[1]) else 0)
