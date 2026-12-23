"""Look up a parts list in a database of known flaws, and count the parts that nobody could look up.

    python scan.py LIST.cdx.json PRODUCT.zip scan.json              (needs the network, and pip install pip-audit)

The database is PyPI's, asked through pip-audit. It knows Python packages and nothing else. For the whole list take a
scanner that reads parts lists, such as OSV-Scanner. Chapter 11 has the command.
"""
import hashlib, json, subprocess, sys, tempfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import parts


def scan(sbom: dict, product: Path) -> dict:
    """What was asked, on which day, about which file. A report without the product's hash is about some product."""
    asked, entries = {}, list(parts.walk(sbom["components"]))
    for p in entries:
        kind, _, rest = p.get("purl", "").partition("/")
        name = rest.split("#")[0].split("?")[0]
        if kind == "pkg:pypi" and "@" in name:
            asked.setdefault(name.replace("@", "=="), []).append(p["name"])
    known = {n for names in asked.values() for n in names}
    with tempfile.TemporaryDirectory() as folder:
        wanted = Path(folder) / "asked.txt"
        wanted.write_text("\n".join(asked), encoding="utf-8")
        done = subprocess.run([sys.executable, "-m", "pip_audit", "-r", str(wanted), "--no-deps", "--disable-pip", "--format", "json",
                               "--progress-spinner", "off"], capture_output=True, text=True, encoding="utf-8")
    if done.returncode not in (0, 1):                      # 1 means that it found something
        raise SystemExit("the scan didn't run: " + done.stderr[-400:])
    answer = json.loads(done.stdout)["dependencies"]
    return {"product": {"name": product.name, "sha256": hashlib.sha256(product.read_bytes()).hexdigest()},
            "date": datetime.now(timezone.utc).date().isoformat(), "tool": f"pip-audit {metadata.version('pip-audit')}", "database": "PyPI",
            "entries": len(entries), "packages looked up": sorted(asked), "nobody asked about": [p["name"] for p in entries if p["name"] not in known],
            "findings": [{"flaw": v["id"], "part": f"pkg:pypi/{d['name']}@{d['version']}", "fixed in": v["fix_versions"], "about": v.get("description", "")}
                         for d in answer for v in d["vulns"]]}


if __name__ == "__main__":
    sbom, product, out = map(Path, sys.argv[1:])
    report = scan(json.loads(sbom.read_text(encoding="utf-8")), product)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{report['date']}, {report['tool']}, database {report['database']}")
    print(f"looked up {len(report['packages looked up'])} packages, known flaws: {len(report['findings'])}")
    print(f"nobody asked about {len(report['nobody asked about'])} of the {report['entries']} entries")
