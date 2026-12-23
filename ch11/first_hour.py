"""The first hour after an announcement: two independent looks at every release.

    python first_hour.py ADVISORY WORD CANARY
    python first_hour.py advisories/GHSA-j7hp-h8jx-5ppr.json webp pkg:pypi/pillow@9.5.0

One look compares the parts lists with the advisory record. The other opens the archived
files and searches the compiled ones for the library's name. Standard library only.

For your own product, write a releases.json with one entry for each release you shipped:

    [{"version": "1.0.0", "sbom": "sboms/one.cdx.json", "file": "archive/one.zip"},
     {"version": "0.9.0", "sbom": null, "file": "unpacked/old"}]

"sbom" is null if there is no parts list. "file" is a zip or the folder of an unpacked
installer. Without it, the program looks for Larkspur's zip.

No advisory record yet? Give it a file that holds {}. Then only the second look can answer.
"""
import sys

from osv import names_of
from search_bytes import compiled_with
from watch import seen
from who_is_affected import HERE, ask, load

QUESTION = {
    "reach": "ask whoever knows the code: can input from outside reach it?",
    "open": "ask the release owner: what is in it, and how do we know?",
    "wait": "nobody today: ask the record again tomorrow",
}


def next_step(verdict, files, record_sees):
    if verdict == "contains" or files:
        return "reach"
    if verdict == "not listed" and files is not None and record_sees:
        return "wait"
    return "open"                            # one of the two looks was blind


def first_hour(advisory, word, canary):
    record = load(advisory)
    if record.get("withdrawn"):
        raise SystemExit(f"{record['id']} was withdrawn on {record['withdrawn']}")
    if "affected" not in record:             # nobody has written a record yet
        record = {"id": "no record yet", "affected": []}
    packages = {(row["package"]["ecosystem"], row["package"]["name"])
                for row in record["affected"] if "package" in row}
    sees = seen(record, canary)
    print("flaw    ", ", ".join(sorted(names_of(record))))
    print("record   names", len(packages), "packages")
    print("canary  ", canary, "seen" if sees else 'MISSED, so "not listed" means nothing yet')
    print(f"\n{'':8} {'by record':11} by file")
    todo = {}
    for release in load("releases.json"):
        version, (verdict, _) = release["version"], ask(release, record)
        archive = HERE / release.get("file", f"archive/larkspur-{version}-win-x64.zip")
        files = None                         # None: no file kept. []: looked, found nothing
        if archive.exists():
            files = [name.rpartition("/")[2] for name in compiled_with(archive, word)]
        shown = "no file kept" if files is None else ", ".join(files) or "nothing found"
        print(f"{version:8} {verdict:11} {shown}")
        todo.setdefault(next_step(verdict, files, sees), []).append(version)
    for step, versions in todo.items():
        print(f"\n{QUESTION[step]}\n         {', '.join(versions)}")


if __name__ == "__main__":
    first_hour(*sys.argv[1:4])
