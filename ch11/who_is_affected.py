"""Ask every release, not every parts list, about one advisory.

    python who_is_affected.py ADVISORY [--releases releases.json] [--vex statements.json]
"""
import argparse, json
from pathlib import Path

from osv import is_affected, names_of, rows_for

HERE = Path(__file__).parent


def load(path):
    return json.loads((HERE / path).read_bytes())


def parts_of(thing):
    """Every part on a list, and the parts that are listed inside other parts."""
    inside = thing.get("components", [])
    return inside + [p for part in inside for p in parts_of(part)]


def ask(release, record):
    """One release, one advisory: (verdict, why)."""
    parts = parts_of(load(release["sbom"])) if release["sbom"] else []
    if not parts:                                # no file, or a file that names nothing
        return "unknown", "no parts list"
    hits, named, blind = [], [], []
    for part in parts:
        try:
            if is_affected(record, part["purl"]):
                hits.append(part["purl"])
            if rows_for(record, part["purl"]):
                named.append(part["purl"])
        except (KeyError, ValueError):           # no purl, or a version we can't order
            blind.append(part["name"])
    if hits:
        return "contains", ", ".join(hits)
    if blind:
        return "unknown", "could not judge " + ", ".join(blind)
    return "not listed", ", ".join(named) or "no part of it is named in the record"


def last_word(product, names, vex):
    """The newest statement about this product and this flaw, if anyone has made one."""
    said = [s for s in vex["statements"]
            if product in {p["@id"] for p in s["products"]}
            and names & {s["vulnerability"]["name"], *s["vulnerability"].get("aliases", [])}]
    return max(said, key=lambda s: s.get("timestamp", vex["timestamp"]), default=None)


def main(advisory, releases, vex_file):
    record = load(advisory)
    if record.get("withdrawn"):
        raise SystemExit(f"{record['id']} was withdrawn on {record['withdrawn']}")
    vex = load(vex_file) if vex_file else {"statements": []}
    counts, products = {}, set()
    for release in load(releases):
        product = f"pkg:generic/larkspur@{release['version']}"
        products.add(product)
        verdict, why = ask(release, record)
        word = last_word(product, names_of(record), vex)
        if word:
            verdict, why = word["status"], word.get("justification", "")
        counts[verdict] = counts.get(verdict, 0) + 1
        print(f"{release['version']:7} {verdict:13} {why}".rstrip())
    print(f"asked {sum(counts.values())} releases:",
          ", ".join(f"{n} {verdict}" for verdict, n in counts.items()))
    stray = {p["@id"] for s in vex["statements"] for p in s["products"]} - products
    if stray:
        print("statements about products we never released:", ", ".join(sorted(stray)))


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("advisory")
    options.add_argument("--releases", default="releases.json")
    options.add_argument("--vex")
    args = options.parse_args()
    main(args.advisory, args.releases, args.vex)
