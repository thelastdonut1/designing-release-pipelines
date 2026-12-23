"""Write the made-up Larkspur releases: stand-in zips, parts lists and two indexes.

Larkspur is invented. The packages and versions inside it are real. Release 1.8.0
went out before anyone wrote parts lists. By the evening it has one, made from the
archived file, and two fixed releases exist.
"""
import hashlib, json, zipfile
from pathlib import Path

HERE = Path(__file__).parent
MORNING = [                              # version, shipped, {package: version}
    ("1.8.0", "2021-11", None),
    ("2.0.0", "2022-06", {"pillow": "9.1.1", "platformdirs": "2.5.2"}),
    ("2.2.0", "2023-04", {"pillow": "9.5.0", "platformdirs": "3.2.0"}),
    ("2.4.0", "2023-07", {"pillow": "10.0.0", "platformdirs": "3.8.0"}),
    ("2.4.1", "2023-08", {"pillow": "10.0.0", "platformdirs": "3.10.0"}),
]
EVENING = [("1.8.0", "2021-11", {"pillow": "8.4.0"}), *MORNING[1:3],
           ("2.2.1", "today", {"pillow": "9.5.0", "platformdirs": "3.2.0"}), *MORNING[3:],
           ("2.4.2", "today", {"pillow": "10.0.1", "platformdirs": "3.10.0"})]


def stand_in(version):
    """A zip whose bytes, and so whose hash, are the same on every machine."""
    path = HERE / "dist" / f"larkspur-{version}-win-x64.zip"
    path.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        entry = zipfile.ZipInfo("larkspur/larkspur.py")
        entry.create_system = 3                 # Python writes 0 here on Windows
        z.writestr(entry, f"print('Larkspur {version}')\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_sbom(version, parts):
    known = any(v == version and p for v, _, p in MORNING)
    folder = "sboms" if known else "sboms/added-today"
    sbom = {
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {"component": {
            "type": "application", "name": "larkspur", "version": version,
            "purl": f"pkg:generic/larkspur@{version}",
            "hashes": [{"alg": "SHA-256", "content": stand_in(version)}]}},
        "components": [{"type": "library", "name": n, "version": v,
                        "purl": f"pkg:pypi/{n}@{v}"} for n, v in parts.items()],
    }
    path = f"{folder}/larkspur-{version}.cdx.json"
    (HERE / path).parent.mkdir(parents=True, exist_ok=True)
    (HERE / path).write_text(json.dumps(sbom, indent=2) + "\n")
    return path


for name, releases in ("releases-evening.json", EVENING), ("releases.json", MORNING):
    index = [{"version": v, "shipped": s, "sbom": write_sbom(v, p) if p else None}
             for v, s, p in releases]
    (HERE / name).write_text(json.dumps(index, indent=2) + "\n")
    print(name, len(index), "releases,", sum(r["sbom"] is not None for r in index), "parts lists")
