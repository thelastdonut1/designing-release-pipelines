"""Keep your own list of a repository's tags, and see which one has moved since yesterday.

    python tag_list.py                                        the demonstration in the book, in a throwaway repository
    git ls-remote --tags URL > today.txt                      the same for a real one, once a day
    git diff --no-index -U0 yesterday.txt today.txt           silence means that no tag was moved, added or removed

`git ls-remote` asks the server and needs no clone. A public repository needs no login either. A new release adds a
line, which is expected. A line that changed, or one that is gone, is not.
"""
import os, shutil, subprocess, tempfile
from pathlib import Path

HOME = Path(tempfile.mkdtemp())
ENV = os.environ | {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in
                    (("NAME", "demo"), ("EMAIL", "demo@example.com"), ("DATE", "2026-01-05T09:00:00Z"))}


def git(*args, cwd=HOME, ok=(0,)):           # unsigned and with fixed dates, so the commit IDs are the same for everybody
    command = ["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", "core.autocrlf=false", *args]
    done = subprocess.run(command, cwd=cwd, env=ENV, capture_output=True, text=True)
    if done.returncode not in ok:
        raise SystemExit(done.stderr)
    return done.stdout


def commit(text):
    (HOME / "larkspur" / "app.py").write_text(text, newline="\n")
    git("add", ".", cwd=HOME / "larkspur")
    git("commit", "-q", "-m", text.strip(), cwd=HOME / "larkspur")


git("init", "-q", "-b", "main", "larkspur")
for version in ("2.4.0", "2.4.1"):
    commit(f'print("Larkspur {version}")\n')
    git("tag", "v" + version, cwd=HOME / "larkspur")
(HOME / "yesterday.txt").write_text(git("ls-remote", "--tags", str(HOME / "larkspur")), newline="\n")

commit('print("something else")\n')
git("tag", "-f", "v2.4.1", cwd=HOME / "larkspur")
(HOME / "today.txt").write_text(git("ls-remote", "--tags", str(HOME / "larkspur")), newline="\n")
print(git("diff", "--no-index", "-U0", "yesterday.txt", "today.txt", ok=(0, 1)), end="")
shutil.rmtree(HOME, ignore_errors=True)
