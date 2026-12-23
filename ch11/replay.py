"""Ask one question of every version of the record GitHub published.

advisories/history holds the 19 versions in the advisory database's Git history,
fetched on 22 December 2026. The data is GitHub's, under CC BY 4.0.
"""
import json
from pathlib import Path

from osv import is_affected

HISTORY = Path(__file__).parent / "advisories/history"
last = None
for entry in json.loads((HISTORY / "index.json").read_text()):
    record = json.loads((HISTORY / entry["file"]).read_text())
    packages = {(a["package"]["ecosystem"], a["package"]["name"]) for a in record["affected"]}
    answer = is_affected(record, "pkg:pypi/pillow@9.5.0")
    if (len(packages), answer) != last:
        print(f"{entry['committed'][:10]}  {len(packages):2} packages  "
              f"pillow 9.5.0: {'affected' if answer else 'not listed'}")
    last = len(packages), answer
