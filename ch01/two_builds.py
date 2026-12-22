"""Clone one commit twice, build both, compare."""
import hashlib, os, subprocess, tempfile, time, zipfile
from pathlib import Path
from shelf import build

ENV = {**os.environ, "GIT_DEFAULT_HASH": "sha1"}
for who in ("AUTHOR", "COMMITTER"):                # fixed, so that the commit ID is always the same
    ENV |= {f"GIT_{who}_NAME": "demo", f"GIT_{who}_EMAIL": "demo@example.com",
            f"GIT_{who}_DATE": "2026-01-05T10:00:00+00:00"}
work = Path(tempfile.mkdtemp())


def git(*args, cwd=work):
    settings = ["-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]
    return subprocess.run(["git", *settings, *args], cwd=cwd, env=ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


origin = work / "origin"
origin.mkdir()
(origin / "app.py").write_text('print("hello")\n', newline="\n")
git("init", "-q", cwd=origin); git("add", ".", cwd=origin); git("commit", "-q", "-m", "Say hello", cwd=origin)

git("clone", "-q", "origin", "clone_a")
time.sleep(3)                                      # zip files count time in steps of two seconds
git("clone", "-q", "origin", "clone_b")

files = {}
for name in ("clone_a", "clone_b"):
    out = build(work / name, work / f"{name}.zip")
    files[name] = out.read_bytes()
    print(name, "commit", git("rev-parse", "--short", "HEAD", cwd=work / name),
          "sha256", hashlib.sha256(files[name]).hexdigest()[:16])

a, b = files.values()
print(len(a), "bytes each, different at offsets", [i for i, (x, y) in enumerate(zip(a, b)) if x != y])
for name in files:
    entry = zipfile.ZipFile(work / f"{name}.zip").infolist()[0]
    print(name, entry.filename, "modified", "%d-%02d-%02d %02d:%02d:%02d" % entry.date_time)
