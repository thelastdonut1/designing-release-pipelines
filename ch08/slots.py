"""A small updater: whole folders that never change, and one file that remembers.

root/
  state.json     what this copy knows about itself
  2.4.1/         a complete version
  2.5.0/         another one
  staging/       an unfinished version, if there is one
"""
import hashlib, json
from pathlib import Path

from disk import remove, rename, write

FRESH = {"current": "2.4.1", "good": "2.4.1", "tries": 0, "failed": []}


def load(root: Path) -> dict:
    return json.loads((root / "state.json").read_text())


def save(root: Path, state: dict) -> None:
    write(root / "state.new", json.dumps(state).encode())
    rename(root / "state.new", root / "state.json")      # old file or new file, never half


def prepare(root: Path, version: str, files: dict[str, bytes]) -> None:
    """The slow part. The old version keeps running."""
    slot, staging = root / version, root / "staging"
    if not slot.exists():
        remove(staging)                                  # left by an attempt that died
        staging.mkdir()
        for name, data in files.items():
            write(staging / name, data)
        rename(staging, slot)                            # so a slot that exists is complete


def switch(root: Path, version: str) -> None:
    """The quick part, and the commit point. The next start runs this version."""
    save(root, {**load(root), "current": version, "tries": 2})


# ---- the hold: nothing is switched until somebody at the site has said yes ------------
def digest(files: dict[str, bytes]) -> str:
    """One hash over the names and contents of a whole version."""
    lines = [f"{name} {hashlib.sha256(files[name]).hexdigest()}\n" for name in sorted(files)]
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def allow(root: Path, release: str) -> None:
    """Somebody at the site says yes. `release` is the digest in the signed manifest."""
    save(root, {**load(root), "allowed": release})


def is_allowed(root: Path, version: str) -> bool:
    on_disk = {file.name: file.read_bytes() for file in (root / version).iterdir()}
    return digest(on_disk) == load(root).get("allowed")


# ---- the trial: a new version is good once it says so ----------------------------------
def start(root: Path, run) -> str:
    """The launcher. run(folder) starts the program and says whether it got going."""
    state = load(root)
    if state["current"] != state["good"]:                # the current version is on trial
        if state["tries"] == 0:
            state["failed"].append(state["current"])
            state["current"] = state["good"]
        else:
            state["tries"] -= 1                          # spend the try before starting
        save(root, state)
    version = state["current"]
    return f"{version} {'is running' if run(root / version) else 'did not start'}"


def confirm(root: Path) -> None:
    """The program calls this once it knows that it is well."""
    state = load(root)
    save(root, {**state, "good": state["current"]})


def clean(root: Path) -> None:
    """Throw away slots that nothing points at."""
    state = load(root)
    for folder in root.iterdir():
        if folder.is_dir() and folder.name not in (state["current"], state["good"]):
            remove(folder)
