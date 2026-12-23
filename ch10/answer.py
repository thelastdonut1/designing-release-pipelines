"""Answer a customer's questions about one file, starting from the file itself. Run make_release.py first.

    python answer.py            builds a small archive in out/archive, then asks it about three files

The archive holds one sealed folder per shipped file, and beside it what came after the seal: the record of the run and dated
notes, first the approval, then corrections. It also holds the public keys, and a line for every build that never shipped.
"""
import json, shutil, tempfile, zipfile
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

import bundle, make_release, parts, stamp

OUT = Path(__file__).parent / "out"
ARCHIVE = OUT / "archive"
NEVER = "never-shipped.jsonl"


def line_for(folder: Path, became: str) -> dict:
    """What stays of a build that isn't kept: which bytes, from which source, made where and when, and what became of it."""
    facts = json.loads((folder / bundle.LIST).read_text())["predicate"]
    product = next(n for n, role in facts["roles"].items() if role == "product")
    return {"file": product, "sha256": bundle.sha256(folder / product), "commit": facts["commit"],
            "run": facts["run"], "built": facts["scan"]["date"], "became": became}


def add_note(folder: Path, kind: str, says: dict, key) -> None:
    """What comes after the seal goes beside the folder: a signed, dated statement that names the product and the sealed list."""
    subject = next(s for s in json.loads((folder / bundle.LIST).read_text())["subject"] if s["name"].endswith(".zip"))
    sealed = {"name": bundle.LIST, "digest": {"sha256": bundle.sha256(folder / bundle.LIST)}}
    beside = folder.with_name(folder.name + ".later")
    beside.mkdir(exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    raw = json.dumps({"_type": "https://in-toto.io/Statement/v1", "subject": [subject, sealed],
                      "predicateType": f"https://larkspur.example/{kind}/v1", "predicate": {"date": today, **says}}, indent=1).encode()
    number = len(list(beside.glob("[0-9]*.json"))) + 1
    (beside / f"{number:03}.json").write_bytes(raw)
    (beside / f"{number:03}.json.sig").write_bytes(key.sign(raw))


def notes(folder: Path, digest: str, public_key) -> list:
    found = []
    for file in sorted(folder.with_name(folder.name + ".later").glob("[0-9]*.json")):
        raw = file.read_bytes()
        try:
            public_key.verify(file.with_suffix(".json.sig").read_bytes(), raw)
        except (InvalidSignature, FileNotFoundError):
            found.append(f"{file.name} isn't ours, ignored")
            continue
        s = json.loads(raw)
        if s["subject"][0]["digest"]["sha256"] == digest:
            kind = {"approval": "approved       ", "correction": "corrected since"}[s["predicateType"].split("/")[-2]]
            found.append(f"{kind}  {s['predicate']['date']}: {s['predicate']['says']}")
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
        roles = {role: n for n, role in facts["roles"].items()}
        for package in json.loads((folder / roles["release record"]).read_text())["files"]:
            said += [f"sha256 {digest[:12]}, {f['name']} inside {package['name']}" for f in package["contains"] if f["sha256"] == digest][:1]
        if facts["roles"].get(names.get(digest)) != "product":
            continue
        day = stamp.stamped_on(folder / bundle.SIGNATURE, folder / bundle.STAMP, archive / "keys" / "clock.crt") if (folder / bundle.STAMP).exists() else ""
        sbom = json.loads((folder / roles["sbom"]).read_text())
        tests, run = facts["tests"], facts["run"].split("/runs/")[-1].split("/")
        said += [f"sha256 {digest[:12]}, released as {names[digest]}",
                 f"our folder       {'; '.join(wrong['files'] + wrong['agreement']) or 'signature good, nothing missing, papers agree'}{', stamped ' + day if day else ', but the stamp fits another signature' if stamp.HAVE_OPENSSL and (folder / bundle.STAMP).exists() else ''}",
                 f"what is in it    {sum(1 for _ in parts.walk(sbom['components']))} parts, by our own word {sbom['compositions'][0]['aggregate']}",
                 f"where from       commit {facts['commit'][:12]}, run {run[0]}, attempt {run[-1]}",
                 f"what we checked  {tests['passed']} tests passed, {tests['failed']} failed, {tests['skipped']} skipped; scanned on {facts['scan']['date']}",
                 "about this file  " + ("no, see above" if wrong["agreement"] else "parts list, provenance, tests and scan name its hash")]
        said += notes(folder, digest, public_key)
    return said or [f"sha256 {digest[:12]}, no record of it, as a release or as a build"]


def fill_archive(key) -> Path:
    shutil.rmtree(ARCHIVE, ignore_errors=True)
    product = next((OUT / "release").glob("*.zip"))
    folder = Path(shutil.copytree(OUT / "release", ARCHIVE / product.stem))
    shutil.copytree(OUT / "release.later", ARCHIVE / (product.stem + ".later"))
    (ARCHIVE / "keys").mkdir()
    shutil.copy(OUT / "key.pub", ARCHIVE / "keys" / "larkspur.pub")
    if stamp.HAVE_OPENSSL:
        shutil.copy(OUT / "clock" / "clock.crt", ARCHIVE / "keys" / "clock.crt")
    line = line_for(OUT / "attempt-1", "replaced by attempt 2, not published")
    (ARCHIVE / NEVER).write_text(json.dumps(line) + "\n")
    add_note(folder, "approval", {"by": "the release owner", "says": "release it; not a substantial modification, repairs only"}, key)
    for says in ("FriBiDi, zlib and libimagequant aren't in the zip", "AOM, dav1d, libyuv and bzip2 are in the zip, but not listed"):
        add_note(folder, "correction", {"about": f"{product.stem}.cdx.json", "says": says}, key)
    return folder


if __name__ == "__main__":
    folder = fill_archive(make_release.signing_key())
    public = Ed25519PublicKey.from_public_bytes((OUT / "key.pub").read_bytes())
    product = next(folder.glob("*.zip"))
    with tempfile.TemporaryDirectory() as d:
        altered = Path(d) / product.name
        data = bytearray(product.read_bytes()); data[len(data) // 2] ^= 1
        altered.write_bytes(data)
        installed = Path(d) / "app.py"
        with zipfile.ZipFile(product) as z:
            installed.write_bytes(z.read("larkspur/app.py"))
        for title, file in (("the customer's file", product), ("a file from an installed copy", installed), ("a zip of attempt 1", next((OUT / "attempt-1").glob("*.zip"))),
                            ("the first one, one bit changed", altered)):
            print(title, *("  " + s for s in answer(file, ARCHIVE, public)), "", sep="\n")
        # what the customer gets: the parts list, provenance and the signed list with its stamp, and none of the other papers
        handed = Path(shutil.copytree(folder, Path(d) / "handed"))
        for private in ("decisions.json", "record.json", "scan.json", "settings.json", "tests.xml"):
            (handed / private).unlink()
        wrong = bundle.check(handed, public)
        print("what we sent, checked by the customer")
        print("  signature          ", "BAD" if wrong["signature"] else "ok")
        print("  files              ", "; ".join(wrong["files"]) or "ok")
        print("  about another file ", ", ".join(wrong["agreement"]) or "none")
    print("\nthe line that attempt 1 left:\n" + (ARCHIVE / NEVER).read_text())
    for p in sorted(ARCHIVE.rglob("*")):
        print(f"{'  ' * (len(p.relative_to(ARCHIVE).parts) - 1)}{p.name}{'/' if p.is_dir() else ''}")
