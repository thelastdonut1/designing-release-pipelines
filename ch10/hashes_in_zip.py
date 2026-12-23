"""Do the hashes on our parts list belong to files that a customer has? Run make_release.py first."""
import hashlib, json, zipfile
from pathlib import Path

import parts

OUT = Path(__file__).parent / "out" / "release"
with zipfile.ZipFile(next(OUT.glob("*.zip"))) as z:
    shipped = {hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist()}
sbom = json.loads(next(OUT.glob("*.cdx.json")).read_text())
hashes = [h["content"] for p in parts.walk(sbom["components"]) for h in p.get("hashes", []) if h["alg"] == "SHA-256"]
print(f"{len(hashes)} hashes on the list, {len(shipped)} different files in the zip, {len(shipped & set(hashes))} in both")
