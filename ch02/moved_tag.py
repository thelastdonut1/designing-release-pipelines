"""Two people, one repository, one tag name, two commits. Then: what a push of a tag refuses.

    python moved_tag.py            needs git on the PATH, works in a temporary folder
"""
import os, subprocess, tempfile
from pathlib import Path

ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com",
                    "GIT_AUTHOR_DATE": "2026-12-22T12:00:00Z",          # fixed, so the IDs repeat
                    "GIT_COMMITTER_DATE": "2026-12-22T12:00:00Z"}


def git(where: Path, *args: str) -> tuple[int, list[str]]:
    done = subprocess.run(["git", *args], cwd=where, env=ENV, capture_output=True, text=True)
    return done.returncode, (done.stdout + done.stderr).strip().splitlines()


def commit(where: Path, message: str) -> str:
    (where / "app.py").write_text(f"print('{message}')\n", newline="\n")
    git(where, "add", ".")
    git(where, "commit", "-q", "-m", message)
    return git(where, "rev-parse", "HEAD")[1][0]


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    git(root, "init", "-q", "--bare", "-b", "main", "origin")
    for person in ("ann", "ben"):
        git(root, "clone", "-q", "origin", person)
    ann, ben = root / "ann", root / "ben"

    first = commit(ann, "first try")                       # Ann releases 2.4.1
    git(ann, "tag", "v2.4.1")
    git(ann, "push", "-q", "origin", "main", "v2.4.1")
    git(ben, "pull", "-q", "origin", "main", "--tags")     # Ben fetches it
    second = commit(ann, "second try")                     # Ann finds a mistake and moves the tag
    git(ann, "tag", "-f", "v2.4.1")
    git(ann, "push", "-q", "--force", "origin", "main", "v2.4.1")

    print("ben$ git fetch --tags")
    print("\n".join(line for line in git(ben, "fetch", "--tags")[1] if "v2.4.1" in line))
    for person in (ann, ben):
        print(f"{person.name}: v2.4.1 is", git(person, "log", "-1", "--format=%h %s", "v2.4.1")[1][0])

    print("\ngit push origin COMMIT:refs/tags/v2.4.2")
    for title, commit_id in (("the name is free", second), ("the same commit again", second),
                             ("a different commit", first)):
        code, said = git(ann, "push", "origin", f"{commit_id}:refs/tags/v2.4.2")
        words = ("[new tag]", "Everything up-to-date", "[rejected]", "(already exists)")
        heard = " ".join(word for word in words if any(word in line for line in said))
        print(f"{title:23}  {heard:28}  exit code {code}")
