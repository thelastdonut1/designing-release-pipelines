"""Does the version that was asked for match the one in the source? Run this before building anything.

    python agree.py v2.4.1

In a workflow that a tag has started, pass "$GITHUB_REF_NAME", GitHub's variable with the tag's name. If somebody types
the version to start the run, pass that. It reads version.txt in the current folder. agree.sh is the same test in shell.
"""
import sys
from pathlib import Path

asked = sys.argv[1]                               # v2.4.1, what the run was started for
declared = Path("version.txt").read_text().strip()
if asked.removeprefix("v") != declared:
    sys.exit(f"asked for {asked}, but the source says {declared}")
