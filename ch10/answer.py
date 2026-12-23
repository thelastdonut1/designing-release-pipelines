"""Answer a customer's questions about one file, starting from the file itself. Run make_release.py first.

    python answer.py            builds a small archive in out/archive, then asks it about three files

The archive holds one sealed folder per shipped file, corrections beside it, and a line for every build that never shipped.
"""
import json, shutil, tempfile
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

import bundle, make_release, parts

OUT = Path(__file__).parent / "out"
ARCHIVE = OUT / "archive"
NEVER = "never-shipped.jsonl"


def line_for(folder: Path, became: str) -> dict:
    """What stays of a build that isn't kept: which bytes, from which source, made where and when, and what became of it."""
    facts = json.loads((folder / bundle.LIST).read_text())["predicate"]
    product = next(n for n, role in facts["roles"].items() if role == "product")
    return {"file": product, "sha256": bundle.sha256(folder / product), "commit": facts["commit"],
            "run": facts["run"], "built": facts["scan"]["date"], "became": became}


def correct(folder: Path, about: str, says: str, key) -> None:
    """A correction goes beside the sealed folder: a signed, dated statement that names the same product hash."""
    subject = next(s for s in json.loads((folder / bundle.LIST).read_text())["subject"] if s["name"].endswith(".zip"))
    beside = folder.with_name(folder.name + ".later")
    beside.mkdir(exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    raw = json.dumps({"_type": "https://in-toto.io/Statement/v1", "subject": [subject],
                      "predicateType": "https://larkspur.example/correction/v1",
                      "predicate": {"date": today, "about": about, "says": says}}, indent=1).encode()
    number = len(list(beside.glob("*.json"))) + 1
    (beside / f"{number:03}.json").write_bytes(raw)
    (beside / f"{number:03}.json.sig").write_bytes(key.sign(raw))


def corrections(folder: Path, digest: str, public_key) -> list:
    found = []
    for file in sorted(folder.with_name(folder.name + ".later").glob("*.json")):
        raw = file.read_bytes()
        try:
            public_key.verify(file.with_suffix(".json.sig").read_bytes(), raw)
        except (InvalidSignature, FileNotFoundError):
            found.append(f"{file.name} isn't ours, ignored")
            continue
        s = json.loads(raw)
        if s["subject"][0]["digest"]["sha256"] == digest:
            found.append(f"{s['predicate']['date']}: {s['predicate']['says']}")
    return found


def answer(file: Path, archive: Path, public_key) -> list:
    """What we can say about exactly these bytes. The hash finds the folder; the folder never picks the file."""
    digest, said = bundle.sha256(file), []
    for line in map(json.loads, (archive / NEVER).read_text().splitlines()):
        if line["sha256"] == digest:                        # keep looking: one hash can have several lines
            said.append(f"sha256 {digest[:12]}, never shipped: {line['became']}")
    for folder in sorted(p.parent for p in archive.glob(f"*/{bundle.LIST}")):
        wrong = bundle.check(folder, public_key)
        if wrong["signature"]:
            continue                                        # not our list, so nothing in it counts
        statement = json.loads((folder / bundle.LIST).read_text())
        names = {s["digest"]["sha256"]: s["name"] for s in statement["subject"]}
        facts = statement["predicate"]
        if facts["roles"].get(names.get(digest)) != "product":
            continue
        roles = {role: n for n, role in facts["roles"].items()}
        sbom = json.loads((folder / roles["sbom"]).read_text())
        tests, run = facts["tests"], facts["run"].split("/runs/")[-1].split("/")
        said += [f"sha256 {digest[:12]}, released as {names[digest]}",
                 f"our folder       {'; '.join(wrong['files'] + wrong['agreement']) or 'signature good, nothing missing, papers agree'}",
                 f"what is in it    {sum(1 for _ in parts.walk(sbom['components']))} parts, by our own word {sbom['compositions'][0]['aggregate']}",
                 f"where from       commit {facts['commit'][:12]}, run {run[0]}, attempt {run[-1]}",
                 f"what we checked  {tests['passed']} tests passed, {tests['failed']} failed, {tests['skipped']} skipped; scanned on {facts['scan']['date']}",
                 "about this file  " + ("no, see above" if wrong["agreement"] else "parts list, provenance and test report name its hash")]
        said += [f"corrected since  {c}" for c in corrections(folder, digest, public_key)]
    return said or [f"sha256 {digest[:12]}, no record of it, as a release or as a build"]


def fill_archive(key) -> Path:
    shutil.rmtree(ARCHIVE, ignore_errors=True)
    product = next((OUT / "release").glob("*.zip"))
    folder = Path(shutil.copytree(OUT / "release", ARCHIVE / product.stem))
    line = line_for(OUT / "attempt-1", "replaced by attempt 2, not published")
    (ARCHIVE / NEVER).write_text(json.dumps(line) + "\n")
    for says in ("FriBiDi, zlib and libimagequant aren't in the zip", "AOM, dav1d, libyuv and bzip2 are in the zip, but not listed"):
        correct(folder, f"{product.stem}.cdx.json", says, key)
    return folder


if __name__ == "__main__":
    folder = fill_archive(make_release.signing_key())
    public = Ed25519PublicKey.from_public_bytes((OUT / "key.pub").read_bytes())
    product = next(folder.glob("*.zip"))
    with tempfile.TemporaryDirectory() as d:
        altered = Path(d) / product.name
        data = bytearray(product.read_bytes()); data[len(data) // 2] ^= 1
        altered.write_bytes(data)
        for title, file in (("the customer's file", product), ("a zip of attempt 1", next((OUT / "attempt-1").glob("*.zip"))),
                            ("the first one, one bit changed", altered)):
            print(title, *("  " + s for s in answer(file, ARCHIVE, public)), "", sep="\n")
        # what the customer gets: the parts list, provenance and the signed list, but not the test and scan reports
        handed = Path(shutil.copytree(folder, Path(d) / "handed"))
        for private in ("tests.xml", "scan.json"):
            (handed / private).unlink()
        wrong = bundle.check(handed, public)
        print("what we sent, checked by the customer")
        print("  signature          ", "BAD" if wrong["signature"] else "ok")
        print("  files              ", "; ".join(wrong["files"]) or "ok")
        print("  about another file ", ", ".join(wrong["agreement"]) or "none")
    print("\nthe line that attempt 1 left:\n" + (ARCHIVE / NEVER).read_text())
    for p in sorted(ARCHIVE.rglob("*")):
        print(f"{'  ' * (len(p.relative_to(ARCHIVE).parts) - 1)}{p.name}{'/' if p.is_dir() else ''}")
