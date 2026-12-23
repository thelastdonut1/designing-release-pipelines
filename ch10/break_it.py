"""Damage a sealed folder in different ways and see which question catches it. Run make_release.py first."""
import json, shutil, sys, tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

import bundle, make_release

OUT = Path(__file__).parent / "out"
PUBLIC = Ed25519PublicKey.from_public_bytes((OUT / "key.pub").read_bytes())
SBOM = next((OUT / "release").glob("*.cdx.json")).name
PRODUCT = next((OUT / "release").glob("*.zip")).name


def flip(name):
    def damage(folder):
        data = bytearray((folder / name).read_bytes())
        data[len(data) // 2] ^= 1
        (folder / name).write_bytes(data)
    return damage


def delete_scan(folder):
    (folder / "scan.json").unlink()


def add_file(folder):
    (folder / "notes.txt").write_text("trust me")


def never_scanned(folder):
    """The scan step was skipped, and everything else was sealed properly."""
    (folder / "scan.json").unlink()
    facts = json.loads((folder / bundle.LIST).read_text())["predicate"]
    roles = {n: role for n, role in facts.pop("roles").items() if role != "scan"}
    bundle.seal(folder, roles, facts, make_release.signing_key())


def edit_and_update(folder):
    """An attacker removes OpenSSL from the parts list and corrects the hash in our list. No key, though."""
    sbom = json.loads((folder / SBOM).read_text())
    for part in sbom["components"]:
        part["components"] = [c for c in part.get("components", []) if c["name"] != "openssl"]
    (folder / SBOM).write_text(json.dumps(sbom, indent=1))
    statement = json.loads((folder / bundle.LIST).read_text())
    for s in statement["subject"]:
        s["digest"]["sha256"] = bundle.sha256(folder / s["name"])
    (folder / bundle.LIST).write_text(json.dumps(statement, indent=1))


def leftover_sbom(folder):
    """Our own pipeline picks up the parts list of its first attempt, then seals everything properly."""
    shutil.copy(OUT / "attempt-1" / SBOM, folder / SBOM)
    old = json.loads((folder / bundle.LIST).read_text())["predicate"]
    roles = old.pop("roles")
    bundle.seal(folder, roles, old, make_release.signing_key())


CASES = [
    ("nothing", lambda folder: None),
    ("one bit of the product", flip(PRODUCT)),
    ("one bit of the parts list", flip(SBOM)),
    ("one bit of the test report", flip("tests.xml")),
    ("one bit of release.json", flip(bundle.LIST)),
    ("scan report deleted", delete_scan),
    ("a file added", add_file),
    ("never scanned, sealed", never_scanned),
    ("OpenSSL removed, list corrected", edit_and_update),
    ("parts list of attempt 1, sealed", leftover_sbom),
]

if __name__ == "__main__":
    print(f"{'':32}{'signature':10}{'files':21}about another file")
    for what, damage in CASES:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(shutil.copytree(OUT / "release", Path(d) / "release"))
            damage(folder)
            wrong = bundle.check(folder, PUBLIC)
        files = "; ".join(wrong["files"]).replace(PRODUCT, "product").replace(SBOM, "parts list")
        if wrong["signature"]:
            print(f"{what:32}{'BAD':10}{'not read':21}not read")
        else:
            others = ", ".join(w.removesuffix(" describes another file") for w in wrong["agreement"])
            print(f"{what:32}{'ok':10}{files or 'ok':21}{others or 'none'}")
