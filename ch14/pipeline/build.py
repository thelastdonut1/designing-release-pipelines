"""Step 2, build: turns the commit into one zip that needs nothing but Python 3.11 or up.

Takes in:       the commit (not the folder), and the wheels that requirements.lock names.
Leaves behind:  larkspur-<version>-<platform>.zip, and a .build.json: how it was made.
Run again:      the same commit, wheels and build number give the same bytes, anywhere.
"""
import platform
import re
import sys
import time
import zipfile
from pathlib import Path

from pipeline.common import (
    Stop, git, platform_name, run_program, sha256, to_json)


def source_files(repo: Path, commit: str) -> dict[str, bytes]:
    """Every committed file under larkspur/src, exactly as committed.

    `git archive` would be one command. But where Git is set up to adapt line endings
    (core.autocrlf) it adapts them too, and Windows and Linux would build different bytes.
    """
    root = "larkspur/src/"
    names = git(repo, "ls-tree", "-r", "-z", "--name-only", commit, "--", root).decode()
    return {name.removeprefix(root): git(repo, "cat-file", "blob", f"{commit}:{name}")
            for name in names.split("\0") if name}


def wheels_in(folder: Path) -> dict[str, Path]:
    return {sha256(path.read_bytes()): path for path in folder.glob("*.whl")}


def locked_wheels(repo: Path, commit: str, folder: Path) -> list[tuple[str, str, Path]]:
    """(name, version, wheel) for each line of the lockfile, chosen by hash alone."""
    lock = git(repo, "cat-file", "blob", f"{commit}:larkspur/requirements.lock")
    line = r"^(\S+)==(\S+)((?: \\\n +--hash=sha256:[0-9a-f]{64})+)"
    locked = [(name, version, set(re.findall("[0-9a-f]{64}", hashes)))
              for name, version, hashes in re.findall(line, lock.decode(), re.M)]
    if len(locked) != lock.count(b"=="):
        raise Stop("requirements.lock has a line that this pipeline can't read")

    folder.mkdir(parents=True, exist_ok=True)
    have = wheels_in(folder)
    if not all(hashes & have.keys() for _, _, hashes in locked):    # the network, once
        copy = folder / "requirements.lock"
        copy.write_bytes(lock)
        done = run_program("pip", [
            sys.executable, "-m", "pip", "download", "--quiet", "--no-deps",
            "--disable-pip-version-check", "--only-binary", ":all:",
            "--require-hashes", "-r", str(copy), "-d", str(folder)], 300)
        if done.returncode:
            raise Stop(f"pip did not get the libraries:\n{done.stderr.strip()}")
        have = wheels_in(folder)
    return [(name, version, have[min(hashes & have.keys())])
            for name, version, hashes in locked]


def write_zip(path: Path, contents: dict[str, bytes], date: tuple) -> None:
    """The same contents always give the same file. What usually varies is fixed here."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:   # stored: zlibs differ
        for name in sorted(contents):
            entry = zipfile.ZipInfo(name, date)             # not the time of the checkout
            entry.create_system = 3                         # "Unix", also on Windows
            entry.external_attr = 0o100644 << 16            # a plain file, readable by all
            z.writestr(entry, contents[name])


def perform(run) -> str:
    contents = source_files(run.repo, run.commit)
    about = f'COMMIT = "{run.commit}"\nBUILD = "{run.build}"\n'
    contents["larkspur/_build.py"] = about.encode()
    wheels = locked_wheels(run.repo, run.commit, run.work / "wheels")
    for _, _, path in wheels:
        with zipfile.ZipFile(path) as wheel:
            files = {name: wheel.read(name) for name in wheel.namelist()}
        if files.keys() & contents.keys():
            raise Stop(f"{path.name} would overwrite {files.keys() & contents.keys()}")
        contents |= files
    committed = int(git(run.repo, "show", "-s", "--format=%ct", run.commit))
    write_zip(run.program, contents, time.gmtime(committed)[:6])

    program = run.program.read_bytes()
    run.write(f"{run.name}.build.json", to_json({
        "version": run.version, "commit": run.commit, "build": run.build,
        "started": run.state["started"], "platform": platform_name(),
        "python": platform.python_version(), "system": platform.platform(),
        "inputs": [{"name": name, "version": version, "file": path.name,
                    "sha256": sha256(path.read_bytes())}
                   for name, version, path in wheels],
        "output": {"name": run.program.name, "size": len(program),
                   "sha256": sha256(program)}}))
    return f"{run.program.name}, {len(program)} bytes, sha256 {sha256(program)[:16]}..."
