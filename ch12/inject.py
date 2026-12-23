"""What a runner does with a `run:` step, in miniature, and what a pull request title can do to it.

Needs bash. On Windows, the bash that comes with Git is fine. Start this from a Git Bash window, so that it is
found before the one that belongs to the Windows Subsystem for Linux, which can't open a Windows path.
"""
import os, re, shutil, subprocess, tempfile
from pathlib import Path

PASTED = '''\
title="${{ github.event.pull_request.title }}"
echo "Checking: $title"
[[ "$title" =~ ^(Add|Fix|Remove)" " ]]
'''
PASSED = '''\
echo "Checking: $TITLE"
[[ "$TITLE" =~ ^(Add|Fix|Remove)" " ]]
'''


def run_step(script: str, context: dict, env: dict) -> tuple[str, str, int]:
    fill = lambda s: re.sub(r"\$\{\{\s*(.+?)\s*\}\}", lambda m: context[m[1]], s)
    text = fill(script)                                     # 1. expressions become text
    file = Path(tempfile.mkdtemp()) / "step.sh"
    file.write_text(text, newline="\n")                     # 2. the text becomes a file
    env = os.environ | {name: fill(value) for name, value in env.items()}
    done = subprocess.run([shutil.which("bash"), "-e", str(file)],  # 3. bash reads the file
                          env=env, capture_output=True, text=True)
    return text, done.stdout, done.returncode


if __name__ == "__main__":
    import sys
    modes = {"pasted": (PASTED, {}), "passed": (PASSED, {"TITLE": "${{ github.event.pull_request.title }}"})}
    for how in sys.argv[1:] or modes:
        script, env = modes[how]
        print(f"--- {how} ---")
        for title in ("Fix typo in the manual", "Fix $(whoami)"):
            text, out, code = run_step(script, {"github.event.pull_request.title": title}, env)
            print(f"title: {title}")
            print(f"  bash was given:  {text.splitlines()[0]}")
            print(f"  bash printed:    {out.strip()}")
            print(f"  exit status:     {code}")
