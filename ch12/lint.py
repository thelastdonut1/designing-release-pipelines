"""One line per finding from zizmor (pip install zizmor==1.33.1).

    python lint.py before/larkspur.yml after/larkspur.yml

`--offline` keeps the result the same for everybody. It leaves out the five checks that ask GitHub something:
impostor-commit, known-vulnerable-actions, ref-confusion, ref-version-mismatch and stale-action-refs.
"""
import json, shutil, subprocess, sys
from pathlib import Path

tool = shutil.which("zizmor", path=str(Path(__file__).parent / ".venv/bin")) or shutil.which("zizmor")
for workflow in sys.argv[1:]:
    done = subprocess.run([tool, "--offline", "--no-progress", "--format", "json", workflow],
                          capture_output=True, text=True, encoding="utf-8")
    rows = []
    for finding in json.loads(done.stdout):
        spot = next(where for where in finding["locations"] if where["symbolic"]["kind"] == "Primary")
        line = spot["concrete"]["location"]["start_point"]["row"] + 1
        rows.append((line, finding["determinations"]["severity"], finding["ident"]))
    print(f"{workflow}: {len(rows)} findings, exit status {done.returncode}")
    source = Path(workflow).read_text(encoding="utf-8").splitlines()
    for line, severity, rule in sorted(rows):
        print(f"  {severity:7} {rule:22} {line:3}  {source[line - 1].strip()[:46]}")
