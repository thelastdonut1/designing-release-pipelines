"""Look before you leap: every reason not to install, collected before anything is changed."""
import json, os, shutil, subprocess, tempfile
from pathlib import Path

MB = 1024 * 1024


def number(version: str) -> tuple:
    return tuple(int(part) for part in version.split("."))


def preflight(machine: Path, version: str, need: int, free=lambda p: shutil.disk_usage(p).free) -> list:
    problems, record, lock = [], machine / "registry/larkspur.json", machine / "programs/larkspur/running.lock"
    if free(machine) < 2 * need:                            # the new files, plus the old ones kept for undoing
        problems.append(f"needs {2 * need // MB} MB free on this disk, found {free(machine) // MB} MB")
    if record.exists() and number(json.loads(record.read_text())["version"]) > number(version):
        problems.append(f"a newer version, {json.loads(record.read_text())['version']}, is already installed")
    if lock.exists():
        problems.append(f"Larkspur is running (process {lock.read_text()}); close it and try again")
    for folder in ("programs", "bin", "services", "registry"):
        trial = machine / folder / f"larkspur-{os.getpid()}.tmp"
        try:
            trial.touch(exist_ok=False)                     # asking about rights is unreliable, so try to write
            trial.unlink()
        except OSError as error:
            problems.append(f"can't write to {folder}: {error.strerror}")
    return problems


def contents(machine: Path) -> dict:
    return {p.relative_to(machine): None if p.is_dir() else p.read_text() for p in machine.rglob("*")}


if __name__ == "__main__":
    machine = Path(tempfile.mkdtemp()) / "machine"
    for path, text in {"programs/larkspur/running.lock": "4711", "bin/larkspur": "",
                       "registry/larkspur.json": '{"name": "Larkspur", "version": "2.5.0"}'}.items():
        (machine / path).parent.mkdir(parents=True, exist_ok=True)
        (machine / path).write_text(text)
    (machine / "services").mkdir()
    (machine / "services").chmod(0o555)                     # no effect if you run this as root
    if os.name == "nt":                                     # there it takes a rule: nobody may add a file
        subprocess.run(["icacls", machine / "services", "/deny", "*S-1-1-0:(WD)"], check=True, capture_output=True)
    before = contents(machine)
    problems = preflight(machine, "2.4.1", need=90 * MB, free=lambda p: 95 * MB)
    print("Larkspur 2.4.1 can't be installed. Nothing has been changed.")
    for problem in problems:
        print("  -", problem)
    assert contents(machine) == before and len(problems) >= 3
