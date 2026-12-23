"""Seal a release folder with one signed list, and check a folder somebody hands you.

    python bundle.py FOLDER PUBLIC-KEY-FILE                 asks the three questions, exit code 1 if one answer is bad

The list is an in-toto statement whose subject is every file in the folder. The signature covers only the list, and the
time stamp (stamp.py) covers the signature. The public key is a file of 32 bytes, and it must not come out of the folder.
To seal a folder, call seal() from your pipeline. make_release.py does that, and builds a folder to try this on.
Needs the cryptography package.
"""
import hashlib, json, sys
import xml.etree.ElementTree as ET
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

LIST, SIGNATURE, STAMP = "release.json", "release.json.sig", "release.json.tsr"      # the stamp comes last, and may be missing
REQUIRED = {"product", "sbom", "provenance", "tests", "scan"}
ABOUT = {  # where each document says which file it describes
    "sbom": lambda p: json.loads(p.read_bytes())["metadata"]["component"]["hashes"][0]["content"],
    "provenance": lambda p: json.loads(p.read_bytes())["subject"][0]["digest"]["sha256"],
    "tests": lambda p: ET.parse(p).find(".//property[@name='product-sha256']").get("value"),
    "scan": lambda p: json.loads(p.read_bytes())["product"]["sha256"],
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def about(role: str, path: Path) -> str:
    """The hash that a document gives for the product, or "" if it gives none or can't be read."""
    try:
        return ABOUT[role](path) or ""
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, ET.ParseError):
        return ""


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
    if not (folder / LIST).exists() or not (folder / SIGNATURE).exists():
        wrong["signature"].append("no signed list")
        return wrong
    raw = (folder / LIST).read_bytes()
    try:
        public_key.verify((folder / SIGNATURE).read_bytes(), raw)
    except InvalidSignature:
        wrong["signature"].append("not the list we signed")
        return wrong                                  # don't read what you can't trust
    statement = json.loads(raw)
    listed = {s["name"]: s["digest"]["sha256"] for s in statement["subject"]}
    present = {p.name for p in folder.iterdir()} - {LIST, SIGNATURE, STAMP}
    same = {n for n in listed.keys() & present if sha256(folder / n) == listed[n]}
    wrong["files"] += [f"{n} missing" for n in sorted(listed.keys() - present)]
    wrong["files"] += [f"{n} not listed" for n in sorted(present - listed.keys())]
    wrong["files"] += [f"{n} changed" for n in sorted(listed.keys() & present - same)]

    name = {role: n for n, role in statement["predicate"]["roles"].items()}
    wrong["agreement"] += [f"no {role}" for role in sorted(REQUIRED - name.keys())]
    if name.get("product") in present:
        product = sha256(folder / name["product"])
        for role in ABOUT:
            if name.get(role) in same and about(role, folder / name[role]) != product:
                other = "describes another file" if about(role, folder / name[role]) else "doesn't say which file it is about"
                wrong["agreement"].append(f"{role} {other}")
    return wrong


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    answers = check(Path(sys.argv[1]), Ed25519PublicKey.from_public_bytes(Path(sys.argv[2]).read_bytes()))
    if answers["signature"]:
        raise SystemExit(f"signature           BAD: {answers['signature'][0]}. Don't trust a word in this folder.")
    print("signature           ok")
    print("files              ", "; ".join(answers["files"]) or "ok")
    print("about another file ", "; ".join(answers["agreement"]) or "none")
    sys.exit(bool(answers["files"] or answers["agreement"]))
