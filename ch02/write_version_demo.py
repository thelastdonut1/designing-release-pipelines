"""Three release builds of Larkspur, two of them refused by write_version.py.

    python write_version_demo.py   needs git on the PATH, works in a temporary folder
"""
import os, subprocess, sys, tempfile
from pathlib import Path

STEP = Path(__file__).with_name("write_version.py").resolve()
ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com",
                    "GIT_AUTHOR_DATE": "2026-12-22T12:00:00Z",          # fixed, so the ID repeats
                    "GIT_COMMITTER_DATE": "2026-12-22T12:00:00Z"}
PROGRAM = """from larkspur import _version as v

print("larkspur", v.VERSION)
print("commit", v.COMMIT)
print("build", v.BUILD)
"""

with tempfile.TemporaryDirectory() as folder:
    source = Path(folder)

    def run(*command: str) -> None:
        done = subprocess.run(command, cwd=source, env=ENV, capture_output=True, text=True)
        print((done.stdout + done.stderr).rstrip())

    def build(version: str, number: str) -> None:
        print(f"\n$ python write_version.py {version} {number}")
        done = subprocess.run([sys.executable, STEP, version, number], cwd=source, env=ENV,
                              capture_output=True, text=True)
        if done.returncode:
            return print(done.stderr.rstrip())
        print("$ python -m larkspur --version")
        run(sys.executable, "-m", "larkspur", "--version")

    (source / "larkspur").mkdir()
    (source / "larkspur" / "__main__.py").write_text(PROGRAM, newline="\n")
    (source / "version.txt").write_text("2.4.1\n", newline="\n")
    (source / ".gitignore").write_text("larkspur/_version.py\n", newline="\n")
    for command in (("init", "-q", "-b", "main"), ("add", "."), ("commit", "-q", "-m", "Larkspur 2.4.1")):
        subprocess.run(["git", *command], cwd=source, env=ENV, check=True)

    build("v2.4.1", "1841")
    build("v2.4.2", "1842")
    with (source / "larkspur" / "__main__.py").open("a") as f:
        f.write("# a quick fix\n")
    build("v2.4.1", "1843")
