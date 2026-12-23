"""Refuse a release unless every requirement we promised to prove has a file behind it, and the files are about this release.

    python evidence_gate.py            tries the gate on a made-up release, once complete and five times spoiled

first_version() is the gate as we wrote it at first. It lets the evidence of the release before pass. Don't use it.
"""
import hashlib, json, shutil, tempfile
from pathlib import Path

PROMISED = ["SM-6", "SM-9", "SM-11", "SVV-3", "SUM-2"]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def problems(evidence: Path, shipped: list[Path]) -> list[str]:
    index = json.loads((evidence / "evidence.json").read_text())
    found = [] if shipped else ["there is nothing to release"]
    for file in shipped:
        if index["about"].get(file.name) != digest(file):
            found.append(f"{file.name}: the evidence is about another file")
    for proof in index["proofs"]:
        file = evidence / proof["file"]
        if not file.exists():
            found.append(f"{proof['id']}: {proof['file']} is missing")
        elif digest(file) != proof["sha256"]:
            found.append(f"{proof['id']}: {proof['file']} was changed")
    recorded = {proof["id"] for proof in index["proofs"]}
    found += [f"{want}: nothing recorded" for want in PROMISED if want not in recorded]
    return found


def first_version(evidence: Path) -> list[str]:
    """Never asks which release the evidence is about."""
    index, found = json.loads((evidence / "evidence.json").read_text())["proofs"], []
    for proof in index:
        file = evidence / proof["file"]
        if not file.exists():
            found.append(f"{proof['id']}: {proof['file']} is missing")
        elif digest(file) != proof["sha256"]:
            found.append(f"{proof['id']}: {proof['file']} was changed")
    recorded = {proof["id"] for proof in index}
    return found + [f"{want}: nothing recorded" for want in PROMISED if want not in recorded]


# --- a made-up release to try it on -------------------------------------------------
FILES = {
    "larkspur-{v}-win-x64.zip.sig": ("SM-6", "made-up signature"),
    "larkspur-{v}.cdx.json": ("SM-9", '{"bomFormat": "CycloneDX"}'),
    "decisions.json": ("SM-11", '[{"flaw": "EXAMPLE-2026-1", "decision": "not affected", "why": "never called"}]'),
    "scan.json": ("SVV-3", '{"tool": "scanner", "findings": 1}'),
    "notes-{v}.md": ("SUM-2", "Fixes the crash on start. Restart needed."),
}


def make_release(folder: Path, version: str) -> tuple[Path, list[Path]]:
    """The folder with the evidence, and the files that are about to go out."""
    product, evidence = folder / f"larkspur-{version}-win-x64.zip", folder / f"evidence-{version}"
    product.write_text(f"the program, version {version}")
    evidence.mkdir()
    proofs = []
    for name, (requirement, text) in FILES.items():
        file = evidence / name.format(v=version)
        file.write_text(text)
        proofs.append({"id": requirement, "file": file.name, "sha256": digest(file)})
    index = {"about": {product.name: digest(product)}, "proofs": proofs}
    (evidence / "evidence.json").write_text(json.dumps(index, indent=2))
    return evidence, [product]


def forget_scan(evidence: Path) -> None:
    index = json.loads((evidence / "evidence.json").read_text())
    index["proofs"] = [p for p in index["proofs"] if p["id"] != "SVV-3"]
    (evidence / "evidence.json").write_text(json.dumps(index))


if __name__ == "__main__":
    cases = {
        "complete": lambda e: None,
        "parts list deleted": lambda e: (e / "larkspur-2.4.1.cdx.json").unlink(),
        "decision edited later": lambda e: (e / "decisions.json").write_text("[]"),
        "scan never ran": forget_scan,
    }
    for name, damage in cases.items():
        folder = Path(tempfile.mkdtemp())
        evidence, shipped = make_release(folder, "2.4.1")
        damage(evidence)
        print(f"{name:24}", "; ".join(problems(evidence, shipped)) or "release may go out")
        shutil.rmtree(folder)
    folder = Path(tempfile.mkdtemp())
    print(f"{'an empty folder':24}", "; ".join(problems(make_release(folder, "2.4.1")[0], [])) or "release may go out")
    shutil.rmtree(folder)
    folder = Path(tempfile.mkdtemp())
    old, _ = make_release(folder, "2.4.0")
    _, shipped = make_release(folder, "2.4.1")
    print(f"{'the evidence of 2.4.0':24}", "; ".join(problems(old, shipped)) or "release may go out")
    print(f"\n{'the same, first version':24}", "; ".join(first_version(old)) or "release may go out")
    shutil.rmtree(folder)
