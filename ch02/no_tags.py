"""Why git describe works on your laptop and fails on the build machine.

    python no_tags.py              needs git on the PATH, works in a temporary folder

Four copies of one repository, all at the same commit, which is one commit after the tag v2.4.1. "No tags" is
that commit alone, as GitHub's checkout step leaves it unless told otherwise. "Tags only" is that commit and every
tag, without the commits in between.
"""
import os, subprocess, tempfile
from pathlib import Path

ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com",
                    "GIT_AUTHOR_DATE": "2026-12-22T12:00:00Z",          # fixed, so the IDs repeat
                    "GIT_COMMITTER_DATE": "2026-12-22T12:00:00Z"}


def git(where: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=where, env=ENV, capture_output=True, text=True)
    return (done.stdout + done.stderr).strip().split("\n")[0]


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    git(root, "init", "-q", "-b", "main", "laptop")
    laptop = root / "laptop"
    git(laptop, "commit", "-q", "--allow-empty", "-m", "Larkspur 2.4.1")
    git(laptop, "tag", "v2.4.1")
    git(laptop, "commit", "-q", "--allow-empty", "-m", "Fix the crash")

    origin = laptop.as_uri()
    git(root, "clone", "-q", "--depth", "1", "--no-tags", origin, "one_commit")
    git(root, "clone", "-q", "--depth", "1", "--no-tags", origin, "one_commit_and_tags")
    git(root / "one_commit_and_tags", "fetch", "-q", "--depth", "1", "origin", "refs/tags/*:refs/tags/*")
    git(root, "clone", "-q", origin, "everything")

    for title, name in (("laptop", "laptop"), ("no tags", "one_commit"), ("tags only", "one_commit_and_tags"),
                        ("everything", "everything")):
        print(f"{title:12}{git(root / name, 'describe', '--tags')}")
