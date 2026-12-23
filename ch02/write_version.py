"""Write down what is about to be built, and refuse to guess.

    python write_version.py v2.4.1 1841        in the repository, as the first step of a release build

For another language, change the last statement so that it writes a header or a resource file instead.
List that file in .gitignore: it is made by the build and belongs to no commit.
"""
import subprocess, sys
from pathlib import Path


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.rstrip()


def write_version(asked: str, build: str) -> None:
    declared = Path("version.txt").read_text().strip()
    if asked.removeprefix("v") != declared:
        sys.exit(f"asked for {asked}, but the source says {declared}")
    if changed := git("status", "--porcelain"):
        sys.exit(f"files that nobody committed:\n{changed}")
    commit = git("rev-parse", "HEAD")
    Path("larkspur/_version.py").write_text(
        f'VERSION = "{declared}"\nCOMMIT = "{commit}"\nBUILD = "{build}"\n')


if __name__ == "__main__":
    write_version(*sys.argv[1:3])
