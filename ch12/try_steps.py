"""Run three steps of after/larkspur.yml here, in a made-up repository: the comparison of versions, the page for the
person who approves, and the one that moves the pointer.

    python try_steps.py

The scripts are cut out of the workflow file and run by bash, as on GitHub, with the variables that GitHub would set.
The last one meets a stand-in for `aws` that knows which releases are in the bucket. (Chapter 4's try_recipe.py runs the
whole job against an S3 server.) Needs git and bash. On Windows, start it from a Git Bash window (see inject.py).
"""
import os, re, shutil, subprocess, tempfile, textwrap
from pathlib import Path

WORKFLOW = (Path(__file__).parent / "after" / "larkspur.yml").read_text(encoding="utf-8")
HOME = Path(tempfile.mkdtemp())
REPO = HOME / "larkspur"
ENV = os.environ | {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in
                    (("NAME", "demo"), ("EMAIL", "demo@example.com"), ("DATE", "2026-01-05T09:00:00Z"))}


def script(step: str) -> str:
    """The text of `run: |` in the step with this name, or with this comment behind the bar."""
    found = re.search(rf"- name: {re.escape(step)}\n(?:.*\n)*?( +)run: \|\n((?:\1  .*\n|\n)+)", WORKFLOW) \
        or re.search(rf"( +)- run: \| # {re.escape(step)}.*\n((?:\1    .*\n|\n)+)", WORKFLOW)
    return textwrap.dedent(found[2])


def bash(text: str, **variables) -> subprocess.CompletedProcess:
    file = HOME / "step.sh"
    file.write_text(text, newline="\n")
    return subprocess.run([shutil.which("bash"), "-e", str(file)], cwd=REPO, env=ENV | variables,
                          capture_output=True, text=True, encoding="utf-8")


def git(*args) -> str:
    return subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", "core.autocrlf=false",
                           *args], cwd=REPO, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(message: str, **files) -> None:
    for name, text in files.items():
        path = REPO / name.replace("__", "/").replace("_", ".")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, newline="\n")
    git("add", ".")
    git("commit", "-q", "-m", message)


if not shutil.which("sha256sum"):                      # GitHub's Linux machines have it, a Mac may not
    (HOME / "bin").mkdir()
    (HOME / "bin" / "sha256sum").write_text('#!/bin/sh\nshift\nexec shasum -a 256 "$@"\n')
    (HOME / "bin" / "sha256sum").chmod(0o755)
    ENV["PATH"] = str(HOME / "bin") + os.pathsep + ENV["PATH"]

REPO.mkdir()
git("init", "-q", "-b", "main")
commit("Release 2.4.0", version_txt="2.4.0\n", build_py="print('build')\n", requirements_txt="pillow==12.0.0\n")
git("tag", "v2.4.0")
commit("Read TIFF files", app_py="print('Larkspur')\n")
commit("Release 2.4.1", version_txt="2.4.1\n", requirements_txt="pillow==13.0.0\n")
(REPO / "dist").mkdir()
(REPO / "dist" / "larkspur-2.4.1-setup.exe").write_bytes(b"an installer")
(REPO / "dist" / "larkspur-2.4.1-win-x64.zip").write_bytes(b"a zip")

for typed in ("2.4.1", "2.41.0", "v2.4.1", "2.4.1; whoami"):
    done = bash(script("Compare the version that was typed with the source"), VERSION=typed)
    print(f"typed {typed:14} exit code {done.returncode}  {done.stdout.strip()}".rstrip())


def page() -> str:
    file = HOME / "summary.md"
    file.unlink(missing_ok=True)
    done = bash(script("Show what is waiting for a yes"), VERSION="2.4.1", GITHUB_REF_NAME="main",
                GITHUB_SHA=git("rev-parse", "HEAD"), PAGE="https://github.com/larkspur/larkspur", GITHUB_STEP_SUMMARY=str(file))
    return f"exit code {done.returncode}\n" + file.read_text(encoding="utf-8")


print("\nthe page,", page())
git("tag", "-d", "v2.4.0")
print("the page of a very first release, without a tag,", page())

AWS = """aws() { if [ "$1" = s3 ]; then printf '  PRE %s/\\n' $STORED; else echo "latest.json: $(cat latest.json)"; fi; }\n"""
print("the pointer")
for version, stored in (("2.4.2", "2.2.3 2.4.1 2.4.2"), ("2.2.4", "2.2.3 2.2.4 2.4.1 2.4.2"), ("2.4.1", "2.4.1 2.4.2 2.4.10")):
    done = bash(AWS + script("the pointer moves last"), VERSION=version, STORED=stored)
    print(f"{version} goes out, stored are {stored:24} exit code {done.returncode}  {done.stdout.strip()}{done.stderr.strip()}")
shutil.rmtree(HOME, ignore_errors=True)
