"""Name an action by tag and by commit, then move the tags and see what each name runs.

`setup-compiler` and `fetch-tool` are made up. Each is a Git repository with one small file: what the action
does, and which other action it uses. `run` does what a build service does with a `uses:` line: fetch that
repository, check out that name, do what the file says, and follow it to the next one.
"""
import os, shutil, subprocess, tempfile
from pathlib import Path

HOME = Path(tempfile.mkdtemp())
ENV = os.environ | {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in
                    (("NAME", "demo"), ("EMAIL", "demo@example.com"), ("DATE", "2026-01-05T09:00:00Z"))}


def git(*args, cwd=HOME):                    # unsigned and with fixed dates, so the commit IDs are the same for everybody
    command = ["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args]
    return subprocess.run(command, cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo: str, does: str, uses: str = "") -> str:
    if not (HOME / repo).exists():
        git("init", "-q", repo)
    (HOME / repo / "action.txt").write_text(f"{does}\n{uses}\n", newline="\n")
    git("add", ".", cwd=HOME / repo)
    git("commit", "-q", "-m", does, cwd=HOME / repo)
    return git("rev-parse", "HEAD", cwd=HOME / repo)


def run(uses: str) -> list[str]:
    repo, name = uses.split("@")
    there = Path(tempfile.mkdtemp(dir=HOME)) / repo
    git("clone", "-q", str(HOME / repo), str(there))
    git("checkout", "-q", name, cwd=there)
    does, inner = (there / "action.txt").read_text().split("\n")[:2]
    return [f"{git('rev-parse', '--short=7', 'HEAD', cwd=there)} {does:17}"] + (run(inner) if inner else [])


def show(when: str, lines: list[str]) -> None:
    print(when)
    for uses in lines:
        repo, name = uses.split("@")
        print(f"  {repo}@{name if len(name) < 10 else name[:7] + '...':10}", " -> ".join(["", *run(uses)]).rstrip())


commit("fetch-tool", "fetches tool")
git("tag", "v2", cwd=HOME / "fetch-tool")
good = commit("setup-compiler", "installs compiler", "fetch-tool@v2")
git("tag", "v1", cwd=HOME / "setup-compiler")
by_tag, by_commit = "setup-compiler@v1", f"setup-compiler@{good}"
show("Monday", [by_tag, by_commit])

commit("setup-compiler", "SOMETHING ELSE", "fetch-tool@v2")
git("tag", "-f", "v1", cwd=HOME / "setup-compiler")
show("Tuesday, after someone moved v1 in setup-compiler", [by_tag, by_commit])

commit("fetch-tool", "SOMETHING ELSE")
git("tag", "-f", "v2", cwd=HOME / "fetch-tool")
show("Wednesday, after someone moved v2 in fetch-tool", [by_commit])

shutil.rmtree(HOME, ignore_errors=True)
