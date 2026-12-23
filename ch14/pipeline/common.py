"""Small things that several steps need."""
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path


class Stop(Exception):
    """The pipeline refuses to go on, and the message says why."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def to_json(value) -> bytes:
    """The same value gives the same bytes everywhere, so it can be hashed and signed."""
    return (json.dumps(value, indent=2) + "\n").encode()


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def replace_file(path: Path, data: bytes) -> None:
    """Change a file in one step. A kill leaves the old file or the new one, not a half."""
    unfinished = path.with_name(path.name + ".unfinished")
    unfinished.write_bytes(data)
    os.replace(unfinished, path)


def order(version: str) -> tuple[int, ...]:
    """Versions compared as numbers. As text, 2.10.0 would come before 2.9.0."""
    return tuple(int(number) for number in version.split("."))


def platform_name() -> str:
    """The name that goes into file names: win-x64, macos-arm64, linux-x64."""
    system = {"win32": "win", "darwin": "macos"}.get(sys.platform, sys.platform)
    machine = platform.machine().lower()
    short = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(machine, machine)
    return f"{system}-{short}"


def git(repo: Path, *arguments: str) -> bytes:
    done = subprocess.run(["git", "-C", str(repo), *arguments], capture_output=True)
    if done.returncode:
        error = done.stderr.decode(errors="replace").strip()
        raise Stop(f"git {' '.join(arguments)}: {error}")
    return done.stdout


def tagged_commit(repo: Path, version: str) -> str:
    """The commit that the version's tag stands for at this moment."""
    if not git(repo, "tag", "--list", f"v{version}"):
        raise Stop(f"there is no tag v{version}")
    return git(repo, "rev-parse", f"refs/tags/v{version}^{{commit}}").decode().strip()


def run_program(what: str, command: list, seconds: float, **options):
    """Run another program and catch what it prints. None of them may hold us for ever."""
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=seconds,
                              **options)
    except subprocess.TimeoutExpired:
        raise Stop(f"{what} had not finished after {seconds} seconds") from None


def ask_version(program: Path) -> str:
    """Run a finished zip and return what `--version` prints.

    -I and -S hide this machine's own settings and installed packages from Python. So a
    dependency that is missing from the zip is missing here too, not only at a customer's.
    """
    done = run_program(program.name,
                       [sys.executable, "-I", "-S", str(program), "--version"], 60)
    if done.returncode:
        raise Stop(f"{program.name} does not run: {done.stderr.strip()}")
    return done.stdout.strip()
