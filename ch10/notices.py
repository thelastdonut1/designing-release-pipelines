"""Does the licence text inside the zip cover what the parts list names? Run make_release.py first.

A crude test on purpose: does the part's name occur in the text at all? A name that occurs may still lack its notice.
"""
import json, re, zipfile
from pathlib import Path

import parts

OUT = Path(__file__).parent / "out" / "release"


def silent(text: str, sbom: dict) -> list:
    """Parts whose name doesn't occur in the notices."""
    low = text.lower()

    def found(name: str) -> bool:
        return any(re.search(rf"(?<![a-z0-9]){re.escape(n.strip())}(?![a-z0-9])", low) for n in name.lower().split(" / "))
    return [p["name"] for p in parts.walk(sbom["components"]) if not found(p["name"])]


if __name__ == "__main__":
    with zipfile.ZipFile(next(OUT.glob("*.zip"))) as z:
        text = z.read("THIRD-PARTY-NOTICES.txt").decode()
    sbom = json.loads(next(OUT.glob("*.cdx.json")).read_text())
    entries = list(parts.walk(sbom["components"]))
    missing = silent(text, sbom)
    print(f"notices: {len(text.splitlines())} lines, {len(entries)} parts on the list, {len(missing)} not mentioned in the notices")
    print(", ".join(sorted(missing, key=str.lower)))
