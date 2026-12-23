"""A tag names a commit, and the commit holds the workflow file. So whoever makes the tag picks the workflow.

`main` has a release workflow whose first step stops the run unless the commit is on main. Someone who can push
puts another commit beside main, without that step, and tags it v2.4.2. Nobody merges it.

`start` does what a build service does with an event: take the ref, and read the workflow file from the commit it
names. The two rules at the end are kept outside the repository, the way an environment's settings are.
"""
import fnmatch, os, shutil, subprocess, tempfile
from pathlib import Path

REPO = Path(tempfile.mkdtemp()) / "larkspur"
ENV = os.environ | {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in
                    (("NAME", "demo"), ("EMAIL", "demo@example.com"), ("DATE", "2026-01-05T09:00:00Z"))}
FILE = ".github/workflows/larkspur.yml"
GUARD = "stop unless this commit is on main"
RULES = {"rule: v* tags": "refs/tags/v*", "rule: only main": "refs/heads/main"}      # who may publish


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
    git("commit", "-q", "-m", message)


def start(ref: str) -> dict:
    steps = git("show", f"{ref}:{FILE}").splitlines()              # the file comes from the commit, wherever it is
    on_main = git("merge-base", "--is-ancestor", ref, "main", ok=(0, 1)) == 0
    stopped = GUARD in steps and not on_main                       # the guard only works if it is still there
    allowed = [not stopped and fnmatch.fnmatchcase(ref, pattern) for pattern in RULES.values()]
    return {"commit": git("rev-parse", "--short=7", ref + "^{commit}"), "merged": "yes" if on_main else "no",
            "check in its file": "yes" if GUARD in steps else "gone"} | {
            rule: "publishes" if yes else "refused" for rule, yes in zip(RULES, allowed)}


REPO.mkdir()
git("init", "-q", "-b", "main")
commit([GUARD, "build", "publish"], "Release 2.4.1")
git("tag", "v2.4.1")
git("checkout", "-q", "-b", "side")
commit(["build", "publish"], "Drop one step")
git("tag", "v2.4.2")

runs = {"tag v2.4.1": "refs/tags/v2.4.1", "tag v2.4.2": "refs/tags/v2.4.2",
        "by hand, main": "refs/heads/main", "by hand, side": "refs/heads/side"}
rows = [{"started by": name} | start(ref) for name, ref in runs.items()]
widths = {column: max(len(column), *(len(row[column]) for row in rows)) for column in rows[0]}
print("  ".join(column.ljust(width) for column, width in widths.items()).rstrip())
for row in rows:
    print("  ".join(row[column].ljust(width) for column, width in widths.items()).rstrip())
shutil.rmtree(REPO.parent, ignore_errors=True)
