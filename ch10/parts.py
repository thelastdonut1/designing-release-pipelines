"""The parts list: take what the generator saw, then add what it could not see.

    python parts.py SITE_PACKAGES GENERATED.cdx.json PRODUCT.zip extra-parts.json OUT.cdx.json
"""
import hashlib, json, sys, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path

KEEP = ("type", "name", "version", "purl", "scope", "hashes", "licenses", "author")


def lists_inside(site: Path, package: str) -> list:
    """Parts lists a wheel carries about itself, in <name>-<version>.dist-info/sboms/ (PEP 770)."""
    found = []
    for file in sorted(site.glob(f"{package.replace('-', '_')}-*.dist-info/sboms/*.json")):
        for part in json.loads(file.read_text())["components"]:
            if part["name"].lower() != package:
                found.append({k: part[k] for k in KEEP if k in part})
    return found


def complete(site: Path, generated: dict, product: Path, extra: list) -> dict:
    parts = [p for p in generated["components"] if p["name"] != "pip"]            # pip isn't in the product
    for p in parts:
        inside = lists_inside(site, p["name"])
        if inside:
            p["components"] = [{**q, "bom-ref": f"{p['bom-ref']}/{i}"} for i, q in enumerate(inside)]
    for e in extra:                                                               # kept by hand, in the source tree
        where = [{"name": "larkspur:file", "value": f} for f in e.get("files", {})]
        parts.append({"type": "library", "bom-ref": e["purl"], "name": e["name"], "version": e["version"],
                      "purl": e["purl"], "properties": [{"name": "larkspur:how", "value": e["how"]}, *where]})
    root = {"type": "application", "bom-ref": "larkspur", "name": product.name, "version": product.name.split("-")[1],
            "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(product.read_bytes()).hexdigest()}]}
    return {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1, "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "lifecycles": [{"phase": "build"}], "tools": generated["metadata"]["tools"],
                     "manufacturer": {"name": "Larkspur"}, "component": root},
        "components": parts,
        "dependencies": [{"ref": "larkspur", "dependsOn": [p["bom-ref"] for p in parts]},
                         *(d for d in generated["dependencies"] if not d["ref"].startswith("pip=="))],
        "compositions": [{"aggregate": "incomplete", "assemblies": ["larkspur"]}],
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
    site, generated, product, extra, out = map(Path, sys.argv[1:])
    sbom = complete(site, json.loads(generated.read_text()), product, json.loads(extra.read_text()))
    out.write_text(json.dumps(sbom, indent=1))
    print(f"{out.name}: {sum(1 for _ in walk(sbom['components']))} parts")
