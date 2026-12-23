"""Which of the 17 minimum fields of 2026 does a CycloneDX list fill in?     python fields.py LIST.cdx.json ...

The fields are those of "2026 Minimum Elements for a Software Bill of Materials" (CISA and partner agencies).
Matching them to CycloneDX names is ours. A filled field can still be wrong; this only finds the empty ones.
"""
import json, sys
from pathlib import Path

import parts

ABOUT_THE_LIST = {
    "author": lambda d, m: any(m.get(k) for k in ("authors", "manufacturer", "supplier")),
    "author's signature": lambda d, m: bool(d.get("signature")),
    "format name": lambda d, m: bool(d.get("bomFormat")),
    "format version": lambda d, m: bool(d.get("specVersion")),
    "generation context": lambda d, m: bool(m.get("lifecycles")),
    "time stamp": lambda d, m: bool(m.get("timestamp")),
    "tool name": lambda d, m: any(t.get("name") for t in tools(m)),
    "tool version": lambda d, m: any(t.get("version") for t in tools(m)),
    "version of the list": lambda d, m: bool(d.get("version")),
}
ABOUT_EACH_PART = {
    "name": lambda p: p.get("name"),
    "version": lambda p: p.get("version"),
    "identifier": lambda p: p.get("purl") or p.get("cpe"),
    "license": lambda p: p.get("licenses"),
    "hash and algorithm": lambda p: p.get("hashes"),
    "producer": lambda p: any(p.get(k) for k in ("supplier", "manufacturer", "authors", "author", "publisher")),
}


def tools(metadata: dict) -> list:
    found = metadata.get("tools") or []
    return found if isinstance(found, list) else found.get("components", [])


def missing(sbom: dict) -> list:
    """The fields about the list itself that are empty."""
    return [name for name, has in ABOUT_THE_LIST.items() if not has(sbom, sbom.get("metadata", {}))]


def filled(sbom: dict) -> dict:
    """How many entries fill in each field about a part."""
    entries = list(parts.walk(sbom["components"]))
    count = {name: sum(bool(has(p)) for p in entries) for name, has in ABOUT_EACH_PART.items()}
    related = {d["ref"] for d in sbom.get("dependencies", [])}
    return {"entries": len(entries), **count, "dependencies": sum(p.get("bom-ref") in related for p in entries)}


if __name__ == "__main__":
    lists = {Path(a).name.replace(".cdx.json", ""): json.loads(Path(a).read_text()) for a in sys.argv[1:]}
    wide = max(12, *(len(n) + 2 for n in lists))
    print(f"{'':20}" + "".join(f"{n:>{wide}}" for n in lists))
    rows = {n: filled(d) for n, d in lists.items()}
    for field in next(iter(rows.values())):
        print(f"{field:20}" + "".join(f"{r[field]:>{wide}}" for r in rows.values()))
    for n, d in lists.items():
        print(f"{n}: about the list, missing:", ", ".join(missing(d)) or "nothing")
