"""Read an OSV record and decide whether one package version is affected.

Follows the evaluation rules in the OSV schema for SEMVER and ECOSYSTEM ranges.
Anything it cannot decide is an exception, never a False. Standard library only.
"""
import re
from urllib.parse import unquote


def pypi_key(v):
    """Order final PyPI releases. Anything else is an error, not a guess."""
    if not re.fullmatch(r"\d+(\.\d+)*", v):
        raise ValueError(f"cannot order {v!r}")
    parts = [int(p) for p in v.split(".")]
    while parts[-1:] == [0]:                    # 10.0 and 10.0.0 are one version
        parts.pop()
    return tuple(parts)


def semver_key(v):
    """Semantic Versioning precedence, section 11 of the specification."""
    core, _, pre = v.partition("+")[0].partition("-")
    numbers = tuple(int(n) for n in core.split("."))
    if not pre:
        return numbers, (1,)                    # a release outranks its pre-releases
    ids = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))
    return numbers, (0, ids)


KEY = {"PyPI": pypi_key, "npm": semver_key}     # an ecosystem not listed here raises KeyError
PURL = {"pypi": "PyPI", "npm": "npm", "nuget": "NuGet", "cargo": "crates.io",
        "golang": "Go", "conan": "ConanCenter",
        "generic": None}                        # no registry. A kind not listed raises KeyError


def split_purl(purl):
    """pkg:npm/%40types/node@20.1.0?arch=x64 -> ("npm", "@types/node", "20.1.0")"""
    kind, _, rest = purl.removeprefix("pkg:").partition("/")
    name, version = re.fullmatch(r"(.+?)(?:@([^@/]*))?", re.split("[?#]", rest)[0]).groups()
    return PURL[kind.lower()], unquote(name), unquote(version or "")


def same_name(ecosystem, a, b):
    """Capitals never count: a match too many gets looked at, a missed one doesn't."""
    a, b = a.lower(), b.lower()
    if ecosystem == "PyPI":                     # zope.interface and zope-interface are one project
        a, b = (re.sub(r"[-_.]+", "-", x) for x in (a, b))
    return a == b


def rows_for(record, purl):
    """The parts of the record that talk about this package, whatever the version."""
    ecosystem, name, _ = split_purl(purl)
    return [row for row in record["affected"]
            if row.get("package", {}).get("ecosystem") == ecosystem
            and same_name(ecosystem, row["package"]["name"], name)]


def in_range(version, events, key):
    """The rule for one range: walk the events in order, flipping a switch."""
    def place(v):
        return (0,) if v == "0" else (1, key(v))      # "0" sorts before everything

    here, hit = place(version), False
    for event in sorted(events, key=lambda e: place(*e.values())):
        (kind, bound), = event.items()
        if kind == "introduced" and here >= place(bound):
            hit = True
        elif kind == "fixed" and here >= place(bound):
            hit = False
        elif kind == "last_affected" and here > place(bound):
            hit = False
    return hit


def is_affected(record, purl, key=None):
    ecosystem, _, version = split_purl(purl)
    for row in rows_for(record, purl):
        if version in row.get("versions", []):
            return True
        for r in row.get("ranges", []):
            if r["type"] == "GIT":
                raise ValueError("a GIT range needs a copy of the repository")
            if any("limit" in event for event in r["events"]):
                raise ValueError("we don't handle upper limits")
            if in_range(version, r["events"], key or KEY[ecosystem]):
                return True
    return False


def names_of(record):
    return {record["id"], *record.get("aliases", [])}
