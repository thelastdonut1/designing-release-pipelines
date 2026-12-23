"""Commit Larkspur, build it at that commit, and write down what went in. Needs git and gcc."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
WHEN = "2026-12-22T18:09:09-05:00"
PROGRAM = "larkspur.exe" if os.name == "nt" else "larkspur"      # gcc adds the ending by itself

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / "larkspur"
        shutil.copytree(HERE / "larkspur", root, ignore=shutil.ignore_patterns("__pycache__", "larkspur", "commands.c"))
        (root / ".gitignore").write_text("/larkspur\n/src/commands.c\n__pycache__/\n", newline="\n")  # what the build makes
        (root / "squeeze.lock").write_text("squeeze 1.0 sha256:" + "0" * 64 + "\n", newline="\n")
        env = dict(os.environ, GIT_AUTHOR_DATE=WHEN, GIT_COMMITTER_DATE=WHEN, CACHE_HIT="no")
        git = ["git", "-C", str(root), "-c", "user.name=Larkspur", "-c", "user.email=build@example.com",
               "-c", "commit.gpgsign=false"]
        for step in (["init", "--quiet"], ["add", "."], ["commit", "--quiet", "-m", "Larkspur 2.4.1"]):
            subprocess.run([*git, *step], env=env, check=True)
        with open(root / ".git" / "info" / "exclude", "a") as f:
            f.write("/larkspur.exe\n/larkspur.dSYM/\n")     # Windows, macOS. In .gitignore they would change the commit ID
        env["SOURCE_DATE_EPOCH"] = subprocess.run([*git, "log", "-1", "--format=%ct"], check=True,
                                                  capture_output=True, text=True).stdout.strip()
        code = f"import sys; sys.path.insert(0, {str(root)!r}); import build; build.build(build.Path({str(root)!r}), build.ALL_FIXES)"
        subprocess.run([sys.executable, "-B", "-c", code], env=env, check=True)
        subprocess.run([sys.executable, HERE / "inputs.py", root, root / PROGRAM, root / "squeeze.lock"], env=env, check=True)
