"""The parts list of a Python program: take what the generator saw, then add what it could not see.

    pip install cyclonedx-bom
    cyclonedx-py environment .venv -o generated.cdx.json
    python parts.py .venv/lib/python3.13/site-packages generated.cdx.json larkspur-2.4.1-linux-x64.zip \\
        extra-parts.json larkspur-2.4.1-linux-x64.cdx.json --maker Larkspur --version 2.4.1

On Windows the first argument is .venv\\Lib\\site-packages. extra-parts.json is the file that you keep by hand: a list like
the one in product/, or [] to begin with. Two things are added to what the generator found: the lists that wheels carry
about themselves, and your file. complete() works for any program. gate() and unclaimed() know how Larkspur's zip is laid
out, so adapt those two.
"""
import argparse, hashlib, json, re, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path

KEEP = ("type", "name", "version", "purl", "scope", "hashes", "licenses", "author")


def plain(name: str) -> str:
    """Zope.Interface, zope_interface and zope-interface are one package."""
    return re.sub(r"[-_.]+", "-", name).lower()


def lists_inside(site: Path, package: str) -> list:
    """The parts that a wheel says it contains (PEP 770)."""
    found = []
    for file in sorted(site.glob("*.dist-info/sboms/*.json")):
        if plain(file.parts[-3].split("-")[0]) != plain(package):
            continue
        inside = json.loads(file.read_text(encoding="utf-8"))
        if "components" not in inside:               # an SPDX list, for example
            raise SystemExit(f"{file}: not CycloneDX, so add its parts by hand")
        found += [p for p in walk(inside["components"])
                  if plain(p["name"]) != plain(package)]
    return [{k: p[k] for k in KEEP if k in p} for p in found]


def complete(site: Path, generated: dict, product: Path, extra: list, maker: str = "Larkspur", version: str = "") -> dict:
    short, version = product.name.split("-")[0], version or product.name.split("-")[1]
    parts = [p for p in generated["components"] if p["name"] != "pip"]            # pip isn't in the product
    for p in parts:
        inside = lists_inside(site, p["name"])
        if inside:
            p["components"] = [{**q, "bom-ref": f"{p['bom-ref']}/{i}"} for i, q in enumerate(inside)]
    for e in extra:                                                               # kept by hand, in the source tree
        where = [{"name": f"{short}:file", "value": f} for f in e.get("files", {})]
        parts.append({"type": "library", "bom-ref": e["purl"], "name": e["name"], "version": e["version"],
                      "purl": e["purl"], "properties": [{"name": f"{short}:how", "value": e["how"]}, *where]})
    root = {"type": "application", "bom-ref": short, "name": product.name, "version": version,
            "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(product.read_bytes()).hexdigest()}]}
    return {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1, "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "lifecycles": [{"phase": "build"}], "tools": generated["metadata"]["tools"],
                     "manufacturer": {"name": maker}, "component": root},
        "components": parts,
        "dependencies": [{"ref": short, "dependsOn": [p["bom-ref"] for p in parts]},
                         *(d for d in generated["dependencies"] if not d["ref"].startswith("pip=="))],
        "compositions": [{"aggregate": "incomplete", "assemblies": [short]}],
    }


def walk(parts: list):
    for p in parts:
        yield p
        yield from walk(p.get("components", []))


def unclaimed(product: Path, sbom: dict) -> list:
    """Files in the product that belong to nobody on the list. Every wheel ships its own file list, RECORD."""
    listed = {f"{p['name'].lower()}-{p.get('version')}" for p in sbom["components"]}
    claimed = {q["value"] for p in sbom["components"] for q in p.get("properties", []) if q["name"] == "larkspur:file"}
    with zipfile.ZipFile(product) as z:
        files = set(z.namelist())
        for record in (f for f in files if f.endswith(".dist-info/RECORD")):
            if record.split("/")[1].removesuffix(".dist-info").lower().replace("_", "-") in listed:
                claimed |= {"lib/" + line.rsplit(",", 2)[0] for line in z.read(record).decode().splitlines()}
    ours = {f for f in files if not f.startswith("lib/") and ("/_vendor/" not in f or f.endswith("__init__.py"))}
    return sorted(files - claimed - ours)


def gate(product: Path, sbom: dict, inside: set, last: int) -> list:
    """Reasons not to release. inside: parts we know are there. last: the previous count."""
    parts = list(walk(sbom["components"]))
    if not parts:
        return ["the list is empty"]
    listed = {p["purl"].split("@")[0] for p in parts if "purl" in p}
    shrunk = [f"{len(parts)} entries, {last} last time"] if len(parts) < 0.9 * last else []
    return (shrunk + [f"not listed: {purl}" for purl in sorted(inside - listed)]
            + [f"nobody claims {f}" for f in unclaimed(product, sbom)])


if __name__ == "__main__":
    ask = argparse.ArgumentParser(description="Complete a generated parts list. See the top of this file.")
    for name in ("site", "generated", "product", "extra", "out"):
        ask.add_argument(name, type=Path)
    ask.add_argument("--maker", required=True, help="who makes the program and this list")
    ask.add_argument("--version", required=True)
    a = ask.parse_args()
    sbom = complete(a.site, json.loads(a.generated.read_text(encoding="utf-8")), a.product,
                    json.loads(a.extra.read_text(encoding="utf-8")), a.maker, a.version)
    a.out.write_text(json.dumps(sbom, indent=1), encoding="utf-8")
    print(f"{a.out.name}: {sum(1 for _ in walk(sbom['components']))} parts, {len(sbom['components'])} at the top level")
