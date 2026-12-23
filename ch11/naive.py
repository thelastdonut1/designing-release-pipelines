"""The same question with versions compared as text, then with the real rule."""
import json
from pathlib import Path

from osv import KEY, in_range

HERE = Path(__file__).parent
record = json.loads((HERE / "advisories/GHSA-j7hp-h8jx-5ppr.json").read_text())


def rows(ecosystem, name):
    return [r["events"] for row in record["affected"]
            if (row["package"]["ecosystem"], row["package"]["name"]) == (ecosystem, name)
            for r in row["ranges"]]


def table(ecosystem, name, versions):
    print(f"{name:9} as text  by the rule")
    for v in versions:
        text = any(in_range(v, e, str) for e in rows(ecosystem, name))
        rule = any(in_range(v, e, KEY[ecosystem]) for e in rows(ecosystem, name))
        flag = "" if text == rule else "   <- wrong"
        print(f"{v:14} {'yes' if text else 'no':3}  {'yes' if rule else 'no':3}{flag}")


table("PyPI", "Pillow", ["8.4.0", "9.1.1", "9.5.0", "10.0.0", "10.0.1"])
print()
table("npm", "electron", ["22.3.9", "22.3.23", "22.3.24", "23.3.13", "24.8.2",
                          "26.2.1", "27.0.0-alpha.6", "27.0.0-beta.1", "27.0.0-beta.2"])
