"""Tag a commit, commit again, move the tag. Fixed names and dates give everyone the same commit IDs."""
import os, subprocess, tempfile
from pathlib import Path

ENV = {**os.environ, "GIT_DEFAULT_HASH": "sha1", "GIT_DEFAULT_REF_FORMAT": "files"}
for who in ("AUTHOR", "COMMITTER"):
    ENV |= {f"GIT_{who}_NAME": "demo", f"GIT_{who}_EMAIL": "demo@example.com"}
work = Path(tempfile.mkdtemp())


def git(*args: str, date: str = "") -> str:
    env = ENV | {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else ENV
    settings = ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", "core.autocrlf=false"]
    return subprocess.run(["git", *settings, *args], cwd=work, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def commit(text: str, message: str, date: str) -> None:
    (work / "app.py").write_text(text, newline="\n")
    git("add", "app.py")
    git("commit", "-q", "-m", message, date=date)


def show_tag() -> None:
    raw = (work / ".git/refs/tags/v2.4.1").read_bytes()
    print("$ cat .git/refs/tags/v2.4.1", raw.decode(), sep="\n")
    assert len(raw) == 41 and raw.endswith(b"\n"), "forty characters and a newline"


git("init", "-q")
commit('print("helo")\n', "Say hello", "2026-01-05T10:00:00+00:00")
git("tag", "v2.4.1")
show_tag()
commit('print("hello")\n', "Fix greeting", "2026-01-05T10:05:00+00:00")
print("$ git tag -f v2.4.1", git("tag", "-f", "v2.4.1"), "", sep="\n")
show_tag()
