"""Take the two PowerShell steps out of ../larkspur.yml, unchanged, so that cases.ps1 can try them.

    pip install pyyaml
    python take_out.py
"""
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
jobs = yaml.safe_load((HERE / "../larkspur.yml").read_text(encoding="utf-8"))["jobs"]
steps = {step["name"].split()[0]: step["run"] for step in jobs["sign-program"]["steps"] if "name" in step}
for word, file in (("List", "list.ps1"), ("Check", "check.ps1")):
    (HERE / file).write_text("$ErrorActionPreference = 'stop'\n" + steps[word], encoding="utf-8")   # GitHub adds the first line
    print(file, len(steps[word].splitlines()), "lines")
