"""What the Go toolchain writes into a program by itself, in four situations.

    python stamp.py               needs git and go on the PATH, works in a temporary folder

Go is used because its build command records the Git state without being asked. The program is a
stand-in for Larkspur that prints whatever version it was given.
"""
import os, subprocess, tempfile
from pathlib import Path

ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GOFLAGS": "",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com",
                    "GIT_AUTHOR_DATE": "2026-12-22T12:00:00Z",          # fixed, so the IDs repeat
                    "GIT_COMMITTER_DATE": "2026-12-22T12:00:00Z"}
SOURCE = """package main

import (
\t"fmt"
\t"runtime/debug"
)

func main() {
\tinfo, _ := debug.ReadBuildInfo()
\tfmt.Println("larkspur", info.Main.Version)
}
"""


def run(where: Path, *command: str) -> str:
    done = subprocess.run(command, cwd=where, env=ENV, capture_output=True, text=True)
    return (done.stdout + done.stderr).strip()


def show(title: str, source: Path) -> None:
    program = source.parent / "larkspur.exe"               # outside the source, or it counts as a change
    run(source, "go", "build", "-o", str(program), ".")
    facts = [line.split(None, 1)[1] for line in run(source, "go", "version", "-m", str(program)).splitlines()
             if "vcs.revision" in line or "vcs.modified" in line]
    print(title)
    print("  the program says ", run(source, str(program)))
    print("  the file records ", ", ".join(facts))
    print("  git describe says", run(source, "git", "describe", "--tags", "--dirty"))


with tempfile.TemporaryDirectory() as folder:
    origin = Path(folder) / "origin"
    origin.mkdir()
    (origin / "go.mod").write_text("module example.com/larkspur/v2\n\ngo 1.24\n", newline="\n")
    (origin / "main.go").write_text(SOURCE, newline="\n")
    run(origin, "git", "init", "-q", "-b", "main")
    run(origin, "git", "add", ".")
    run(origin, "git", "commit", "-q", "-m", "Larkspur 2.4.1")
    run(origin, "git", "tag", "v2.4.1")
    show("built from the tagged commit", origin)

    with (origin / "main.go").open("a", newline="\n") as f:
        f.write("\n// a quick fix nobody committed\n")
    show("the same, with an edit that was not committed", origin)

    run(origin, "git", "commit", "-qam", "Fix the crash")
    show("one commit later", origin)

    machine = Path(folder) / "build" / "larkspur"
    machine.parent.mkdir()
    run(Path(folder), "git", "clone", "-q", "--depth", "1", "--no-tags", origin.as_uri(), str(machine))
    show("the same commit on a build machine that fetched no tags", machine)
