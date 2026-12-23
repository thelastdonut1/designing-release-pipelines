"""The merge step as it was at first, next to the one we use. Run make_release.py first.

The first version copied six fields from each wheel's list. Same parts, same verdict from the gate, licenses gone.
"""
import json
from pathlib import Path

import fields, make_release, parts

OUT = Path(__file__).parent / "out"
SIX = ("type", "name", "version", "purl", "scope", "hashes")

_, site = make_release.environment()
product = next((OUT / "release").glob("*.zip"))
extra = json.loads((make_release.PRODUCT / "extra-parts.json").read_text())
for label, keep in (("six fields copied", SIX), ("as it is now", parts.KEEP)):
    parts.KEEP = keep
    sbom = parts.complete(site, json.loads((OUT / "generated.cdx.json").read_text()), product, extra)
    stopped = parts.gate(product, sbom, make_release.INSIDE, make_release.previous_count())
    count = fields.filled(sbom)
    print(f"{label:19}{count['entries']} entries, {count['license']} with a license, {count['producer']} with a producer, "
          f"gate: {'; '.join(stopped) or 'released'}")
