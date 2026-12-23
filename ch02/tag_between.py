"""Run the two Git commands of the job "tag" in tag_between.yml, each time as a new build machine would.

    python tag_between.py          needs git on the PATH, works in a temporary folder

The server is a real Git repository in a folder. Each machine starts with one commit and no tags, which is what GitHub's
checkout step leaves unless it is told otherwise. What this can't show is GitHub's side, the permission to push.
"""
import os, re, shlex, subprocess, tempfile
from pathlib import Path

ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com"}
WORKFLOW = Path(__file__).with_name("tag_between.yml").read_text(encoding="utf-8")
STEP = re.search(r"run: \|\n((?: +git .*\n)+)", WORKFLOW).group(1).strip().split("\n")


def git(where: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=where, env=ENV, capture_output=True, text=True)


def job(root: Path, name: str, branch: str, version: str) -> str:
    """A new machine: fetch one commit, then run the step's commands until one fails, as GitHub's shell does."""
    machine = root / name
    git(root, "clone", "-q", "--depth", "1", "--no-tags", "--branch", branch, (root / "server").as_uri(), name)
    for command in STEP:
        done = git(machine, *shlex.split(command.replace("$VERSION", version))[1:])
        if done.returncode:
            break
    words = ("[new tag]", "Everything up-to-date", "[rejected]", "(already exists)")
    return f"{' '.join(word for word in words if word in done.stderr):28}  exit code {done.returncode}"


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    git(root, "init", "-q", "--bare", "-b", "main", "server")
    git(root, "clone", "-q", "server", "desk")
    for branch in ("main", "later"):
        git(root / "desk", "checkout", "-q", "-B", branch)
        git(root / "desk", "commit", "-q", "--allow-empty", "-m", f"the commit on {branch}")
        git(root / "desk", "push", "-q", "origin", branch)
    print("the name is free        ", job(root, "first", "main", "2.4.1"))
    print("the same commit again   ", job(root, "retry", "main", "2.4.1"))
    print("a different commit      ", job(root, "other", "later", "2.4.1"))
