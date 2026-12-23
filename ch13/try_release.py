"""Run two steps of release.yml here: the comparison of versions, also as a clock starts it, and the note for whoever
opens a run that has stopped.

    python try_release.py

A clock has no form, so GitHub leaves the version empty then. Needs bash. On Windows, start it from a Git Bash window.
"""
import os, re, shutil, subprocess, tempfile, textwrap
from pathlib import Path

WORKFLOW = Path(__file__).with_name("release.yml").read_text(encoding="utf-8")


def script(step):
    """The lines under `run: |` of the step with this name."""
    body = WORKFLOW.split(f"- name: {step}\n", 1)[1].split("run: |\n", 1)[1]
    return textwrap.dedent(re.match(r"(?: {10}.*\n)+", body)[0])


def run(step, folder, **env):
    file = folder / "step.sh"
    file.write_text(script(step), encoding="utf-8", newline="\n")
    return subprocess.run([shutil.which("bash"), "-e", str(file)], cwd=folder, env=os.environ | env,
                          capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "version.txt").write_text("2.4.1\n", encoding="utf-8", newline="\n")
    for typed in ("2.4.1", "2.41.0", ""):
        done = run("Compare the version that was typed with the source", folder, VERSION=typed)
        print(f"typed: {typed or 'nothing':<8} exit code {done.returncode}  {(done.stdout + done.stderr).strip()}".rstrip())
    done = run("Say what to do next", folder, VERSION="2.4.1", GITHUB_STEP_SUMMARY="page.md")
    print("\nthe summary page, exit code", done.returncode)
    print((folder / "page.md").read_text(encoding="utf-8"), end="")
