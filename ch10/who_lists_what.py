"""One product, several parts lists. Which of them names what is really in the zip?

Run make_release.py first. The last column needs a scan of the unpacked zip with OWASP blint 4.2.0:
    blint sbom -q -i out/unpacked/lib -o out/blint.cdx.json
"""
import json, shutil, subprocess, sysconfig
from pathlib import Path

import make_release, parts

OUT = Path(__file__).parent / "out"
product = next((OUT / "release").glob("*.zip"))
tool = shutil.which("cyclonedx-py", path=sysconfig.get_path("scripts"))


def entries(sbom: dict) -> list:
    return [p for p in parts.walk(sbom["components"]) if p["type"] != "cryptographic-asset"]


def names(sbom: dict, purl: str) -> str:
    """Does the list name this package? Or only a file that carries its name?"""
    listed = [p.get("purl", "") for p in entries(sbom)]
    if any(q.split("@")[0].split("?")[0] == purl for q in listed):
        return "yes"
    return "file only" if any(q.startswith("pkg:file/" + purl.split("/")[-1]) for q in listed) else "-"


def load(path: Path) -> dict:
    return json.loads(path.read_text())


_, site = make_release.environment()
lock = json.loads(subprocess.run([tool, "requirements", make_release.PRODUCT / "requirements.txt"],
                                 capture_output=True, text=True, check=True).stdout)
installed = load(OUT / "generated.cdx.json")
wheels = {"components": [p for w in ("cryptography", "pillow") for p in parts.lists_inside(site, w)]}
views = {"lock file": lock, "installed": installed, "wheels": wheels}
if (OUT / "blint.cdx.json").exists():
    views["binaries"] = load(OUT / "blint.cdx.json")
views["ours"] = load(next((OUT / "release").glob("*.cdx.json")))

look_for = {"requests": "pkg:pypi/requests", "OpenSSL 4.1.1": "pkg:generic/openssl", "libpng 1.6.58": "pkg:generic/libpng",
            "appdirs, copied in": "pkg:pypi/appdirs", "pip, not in the zip": "pkg:pypi/pip"}
print(f"{'':21}" + "".join(f"{v:>11}" for v in views))
print(f"{'entries':21}" + "".join(f"{len(entries(s)):>11}" for s in views.values()))
for label, purl in look_for.items():
    print(f"{label:21}" + "".join(f"{names(s, purl):>11}" for s in views.values()))

print()
empty = {"bomFormat": "CycloneDX", "specVersion": "1.4", "version": 1, "components": []}
must, last = make_release.INSIDE, make_release.previous_count()
for label, sbom in (("empty list", empty), ("generator alone", installed), ("completed", views["ours"])):
    reasons = parts.gate(product, sbom, must, last)
    print(f"{label:17}{len(json.dumps(sbom, separators=(',', ':'))):>7} bytes   {reasons[0] if reasons else 'released'}")
    for r in reasons[1:]:
        print(f"{'':33}{r}")
