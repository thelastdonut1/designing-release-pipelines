"""Check our matcher against other people's answers, for every published version.

Needs the network and `pip install packaging`. Node and npm's own semver package
are used for Electron when SEMVER_DIR points at a folder that has it installed.
"""
import json, os, subprocess, urllib.request
from pathlib import Path

from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

from osv import is_affected

HERE = Path(__file__).parent
record = json.loads((HERE / "advisories/GHSA-j7hp-h8jx-5ppr.json").read_text())


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


pillow = list(get("https://pypi.org/pypi/pillow/json")["releases"])
ours, undecided = {}, []
for v in pillow:
    try:
        ours[v] = is_affected(record, f"pkg:pypi/pillow@{v}")
    except ValueError:
        undecided.append(v)
reference = {v: Version(v) < Version("10.0.1") for v in ours}
print(f"Pillow: {len(ours)} versions compared with packaging, "
      f"{sum(ours[v] != reference[v] for v in ours)} differ, undecided: {undecided}")

listed = {v: any(x["id"] == record["id"]
                 for x in get(f"https://pypi.org/pypi/pillow/{v}/json")["vulnerabilities"])
          for v in ours}
print(f"Pillow: {len(listed)} versions compared with PyPI's own list, "
      f"{sum(ours[v] != listed[v] for v in ours)} differ; affected: {sum(ours.values())}")
print("  differ:", [v for v in ours if ours[v] != listed[v]])

electron = [v for v in json.loads(subprocess.run(
    "npm view electron versions --json", shell=True, capture_output=True, text=True).stdout)]
mine = {v: is_affected(record, f"pkg:npm/electron@{v}") for v in electron}
script = """
const semver = require('semver'), rows = JSON.parse(process.argv[1]);
const out = {}; for (const v of JSON.parse(require('fs').readFileSync(0)))
  out[v] = rows.some(([a, b]) => semver.gte(v, a) && semver.lt(v, b));
console.log(JSON.stringify(out));"""
bounds = [[next(iter(e.values())) for e in r["events"]] for row in record["affected"]
          if row["package"]["name"] == "electron" for r in row["ranges"]]
theirs = json.loads(subprocess.run(
    ["node", "-e", script, json.dumps(bounds)], input=json.dumps(electron), text=True,
    capture_output=True, cwd=os.environ["SEMVER_DIR"]).stdout)
print(f"Electron: {len(mine)} versions compared with npm's semver, "
      f"{sum(mine[v] != theirs[v] for v in mine)} differ; affected: {sum(mine.values())}")
text = {v: is_affected(record, f"pkg:npm/electron@{v}", str) for v in electron}
print(f"Electron: compared as text, {sum(mine[v] and not text[v] for v in mine)} of "
      f"{sum(mine.values())} affected versions are missed, "
      f"{sum(text[v] and not mine[v] for v in mine)} wrongly reported")
text = {v: is_affected(record, f"pkg:pypi/pillow@{v}", str) for v in ours}
print(f"Pillow: compared as text, {sum(ours[v] and not text[v] for v in ours)} of "
      f"{sum(ours.values())} affected versions are missed: found {[v for v in ours if text[v]]}")
