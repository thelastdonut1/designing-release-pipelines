"""A small updater: whole folders that never change, and one file that remembers.

root/
  state.json     what this copy knows about itself
  2.4.1/         a complete version
  2.5.0/         another one
  staging/       an unfinished version, if there is one
  *.lock         held while somebody prepares or starts a version, or changes state.json
"""
import hashlib, json
from contextlib import contextmanager
from pathlib import Path

from disk import alone, patiently, remove, rename, write

FRESH = {"current": "2.4.1", "good": "2.4.1", "tries": 0, "failed": []}


def load(root: Path) -> dict:
    return json.loads(patiently((root / "state.json").read_text))


def save(root: Path, state: dict) -> None:
    write(root / "state.new", json.dumps(state).encode())
    rename(root / "state.new", root / "state.json")      # old file or new file, never half


@contextmanager
def changing(root: Path):
    """Hands out the state and saves what has changed, for one program at a time."""
    with alone(root / "state.lock", wait=True):
        state = load(root)
        yield state
        if state != load(root):
            save(root, state)


def prepare(root: Path, version: str, files: dict[str, bytes]) -> bool:
    """The slow part. The old version keeps running. Says whether the slot is complete."""
    slot, staging = root / version, root / "staging"
    with alone(root / "update.lock") as first:           # another window may be at it
        if first and not slot.exists():
            remove(staging)                              # left by an attempt that died
            staging.mkdir()
            for name, data in files.items():
                write(staging / name, data)
            rename(staging, slot)                        # so a slot that exists is complete
    return slot.exists()


def switch(root: Path, version: str) -> None:
    """The quick part, and the commit point. The next start runs this version."""
    with changing(root) as state:
        state.update(current=version, tries=2)


# ---- the hold: nothing is switched until somebody at the site has said yes ------------
def digest(files: dict[str, bytes]) -> str:
    """One hash over the names and contents of a whole version."""
    lines = [f"{name} {hashlib.sha256(files[name]).hexdigest()}\n" for name in sorted(files)]
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def contents(folder: Path) -> dict[str, bytes]:
    """Every file of a version, by its name inside the folder."""
    return {file.relative_to(folder).as_posix(): file.read_bytes() for file in folder.rglob("*") if file.is_file()}


def allow(root: Path, release: str) -> None:
    """Somebody at the site says yes. `release` is the digest in the signed manifest."""
    with changing(root) as state:
        state["allowed"] = release


def is_allowed(root: Path, version: str) -> bool:
    return digest(contents(root / version)) == load(root).get("allowed")


# ---- the trial: a new version is good once it says so ----------------------------------
def start(root: Path, run) -> str:
    """The launcher. run(folder) starts the program and says whether it got going."""
    with alone(root / "start.lock") as first:            # a second click doesn't count
        with changing(root) as state:
            if first and state["current"] != state["good"]:      # it is on trial
                if state["tries"] == 0:
                    state["failed"].append(state["current"])
                    state["current"] = state["good"]
                else:
                    state["tries"] -= 1                  # spend the try before starting
        version = state["current"]
        return f"{version} {'is running' if run(root / version) else 'did not start'}"


def confirm(root: Path, version: str) -> None:
    """The program calls this, with its own version, once it knows that it is well."""
    with changing(root) as state:
        if state["current"] == version:                  # it can't vouch for the next one
            state["good"] = version


def clean(root: Path) -> None:
    """Throw away slots that nothing points at."""
    state = load(root)
    for folder in root.iterdir():
        if folder.is_dir() and folder.name not in (state["current"], state["good"]):
            remove(folder)
