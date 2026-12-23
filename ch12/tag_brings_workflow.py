"""A tag names a commit, and the commit holds the workflow file. So whoever makes the tag picks the workflow.

`main` and `release/2.2` have a release workflow whose first step stops the run unless the commit is on one of these
two branches, where every change has been reviewed. Someone who can push puts another commit beside main, without that
step, and tags it v2.4.2. Nobody merges it. At the end the same commit is pushed as a new branch, release/9.

`start` does what a build service does with an event: take the ref, and read the workflow file from the commit it
names. The two rules at the end are kept outside the repository, the way an environment's settings are.
"""
import fnmatch, os, shutil, subprocess, tempfile
from pathlib import Path

REPO = Path(tempfile.mkdtemp()) / "larkspur"
ENV = os.environ | {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in
                    (("NAME", "demo"), ("EMAIL", "demo@example.com"), ("DATE", "2026-01-05T09:00:00Z"))}
FILE = ".github/workflows/larkspur.yml"
REVIEWED = ["main", "release/2.2"]
GUARD = "stop unless this commit is on main or release/*"
RULES = {"rule: v* tags": ["refs/tags/v*"], "rule: main, release/*": ["refs/heads/main", "refs/heads/release/*"]}


def git(*args, ok=(0,)):
    done = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], cwd=REPO, env=ENV,
                          capture_output=True, text=True)
    if done.returncode not in ok:
        raise SystemExit(done.stderr)
    return done.stdout.strip() if ok == (0,) else done.returncode


def commit(steps: list[str], message: str) -> None:
    (REPO / FILE).parent.mkdir(parents=True, exist_ok=True)
    (REPO / FILE).write_text("\n".join(steps) + "\n", newline="\n")
    git("add", ".")
    git("commit", "-q", "--allow-empty", "-m", message)


def start(ref: str) -> dict:
    steps = git("show", f"{ref}:{FILE}").splitlines()              # the file comes from the commit, wherever it is
    reviewed = any(git("merge-base", "--is-ancestor", ref, branch, ok=(0, 1)) == 0 for branch in REVIEWED)
    stopped = GUARD in steps and not reviewed                      # the check only works if it is still there
    allowed = [not stopped and any(fnmatch.fnmatchcase(ref, p) for p in patterns) for patterns in RULES.values()]
    return {"commit": git("rev-parse", "--short=7", ref + "^{commit}"), "reviewed": "yes" if reviewed else "no",
            "check": "there" if GUARD in steps else "gone"} | {
            rule: "publishes" if yes else "refused" for rule, yes in zip(RULES, allowed)}


REPO.mkdir()
git("init", "-q", "-b", "main")
commit([GUARD, "build", "publish"], "Release 2.2.0")
git("branch", "release/2.2")
commit([GUARD, "build", "publish"], "Release 2.4.1")
git("tag", "v2.4.1")
git("checkout", "-q", "-b", "side")
commit(["build", "publish"], "Drop one step")
git("tag", "v2.4.2")
git("checkout", "-q", "release/2.2")
commit([GUARD, "build", "publish"], "Release 2.2.1")
git("branch", "release/9", "side")                                 # nothing here says who may create such a branch

runs = {"tag v2.4.1": "refs/tags/v2.4.1", "tag v2.4.2": "refs/tags/v2.4.2", "by hand, main": "refs/heads/main",
        "by hand, release/2.2": "refs/heads/release/2.2", "by hand, side": "refs/heads/side",
        "by hand, release/9": "refs/heads/release/9"}
rows = [{"started by": name} | start(ref) for name, ref in runs.items()]
widths = {column: max(len(column), *(len(row[column]) for row in rows)) for column in rows[0]}
print("  ".join(column.ljust(width) for column, width in widths.items()).rstrip())
for row in rows:
    print("  ".join(row[column].ljust(width) for column, width in widths.items()).rstrip())
shutil.rmtree(REPO.parent, ignore_errors=True)
