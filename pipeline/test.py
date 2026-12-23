"""Step 3, test: runs the zip that was built, not the source that it was built from.

Takes in:       the zip, and Larkspur's own tests.
Leaves behind:  a .test.json: the hash of the tested file, and everything the tests said.
Run again:      it only reads the zip, and replaces the report.
"""
import os
import platform
import re
import sys

from pipeline.common import Stop, ask_version, run_program, sha256, to_json


def perform(run) -> str:
    said = ask_version(run.program)
    if said != run.version_line():
        raise Stop(f"the zip says '{said}', and it should say '{run.version_line()}'")

    command = [sys.executable, "-B", "-m", "unittest", "discover", "-v",
               "-s", str(run.repo / "larkspur" / "tests")]
    done = run_program("the test run", command, 600,
                       env={**os.environ, "LARKSPUR": str(run.program)})
    count = re.search(r"^Ran (\d+) test", done.stderr, re.M)
    if done.returncode or not count or count[1] == "0":     # no tests is a failure too
        raise Stop(f"the tests failed:\n{done.stderr}")

    run.write(f"{run.name}.test.json", to_json({
        "tested": {"name": run.program.name, "sha256": sha256(run.program.read_bytes())},
        "python": platform.python_version(), "system": platform.platform(),
        "says": said, "tests": int(count[1]), "output": done.stderr.splitlines()}))
    return f"the zip knows its version, commit and build, and passes {count[1]} tests"
