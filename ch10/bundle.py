"""Seal a release folder with one signed list, and check a folder somebody hands you.

The list is an in-toto statement whose subject is every file in the folder. The signature covers only the list.
Needs the cryptography package. The files next to this one build a folder to try it on.
"""
import hashlib, json
import xml.etree.ElementTree as ET
from pathlib import Path

from cryptography.exceptions import InvalidSignature

LIST, SIGNATURE = "release.json", "release.json.sig"
REQUIRED = {"product", "sbom", "provenance", "tests"}
ABOUT = {  # where each document says which file it describes
    "sbom": lambda p: json.loads(p.read_text())["metadata"]["component"]["hashes"][0]["content"],
    "provenance": lambda p: json.loads(p.read_text())["subject"][0]["digest"]["sha256"],
    "tests": lambda p: ET.parse(p).find(".//property[@name='product-sha256']").get("value"),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal(folder: Path, roles: dict, facts: dict, key) -> None:
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": n, "digest": {"sha256": sha256(folder / n)}}
                    for n in sorted(roles)],
        "predicateType": "https://larkspur.example/release-evidence/v1",
        "predicate": {**facts, "roles": roles},
    }
    raw = json.dumps(statement, indent=1).encode()
    (folder / "release.json").write_bytes(raw)
    (folder / "release.json.sig").write_bytes(key.sign(raw))


def check(folder: Path, public_key) -> dict:
    wrong = {"signature": [], "files": [], "agreement": []}
    raw = (folder / LIST).read_bytes()
    try:
        public_key.verify((folder / SIGNATURE).read_bytes(), raw)
    except InvalidSignature:
        wrong["signature"].append("not the list we signed")
        return wrong                                  # don't read what you can't trust
    statement = json.loads(raw)
    listed = {s["name"]: s["digest"]["sha256"] for s in statement["subject"]}
    present = {p.name for p in folder.iterdir()} - {LIST, SIGNATURE}
    same = {n for n in listed.keys() & present if sha256(folder / n) == listed[n]}
    wrong["files"] += [f"{n} missing" for n in sorted(listed.keys() - present)]
    wrong["files"] += [f"{n} not on the list" for n in sorted(present - listed.keys())]
    wrong["files"] += [f"{n} changed" for n in sorted(listed.keys() & present - same)]

    name = {role: n for n, role in statement["predicate"]["roles"].items()}
    wrong["agreement"] += [f"no {role}" for role in sorted(REQUIRED - name.keys())]
    if name.get("product") in present:
        product = sha256(folder / name["product"])
        for role, read in ABOUT.items():
            if name.get(role) in same and read(folder / name[role]) != product:
                wrong["agreement"].append(f"{role} describes another file")
    return wrong
