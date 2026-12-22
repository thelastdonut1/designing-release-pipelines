import json, os, shutil
from pathlib import Path

FILES = ["setup.exe", "setup.exe.sha256", "sbom.json", "release-notes.md"]


def customer_sees(shelf: Path) -> str:
    latest = json.loads((shelf / "latest.json").read_text())["version"]
    present = [f for f in FILES if (shelf / latest / f).exists()]
    return f"latest is {latest}, {len(present)} of {len(FILES)} files present"


def upload(shelf: Path, version: str, file: str) -> None:
    (shelf / version).mkdir(parents=True, exist_ok=True)
    (shelf / version / file).write_text(f"{file} for {version}")


def set_latest(shelf: Path, version: str) -> None:
    fresh = shelf / "latest.json.tmp"                  # write aside, then swap in one step
    fresh.write_text(json.dumps({"version": version}))
    os.replace(fresh, shelf / "latest.json")


def pointer_first(shelf, version, die_after=None):
    set_latest(shelf, version)
    for n, file in enumerate(FILES):
        if n == die_after:
            raise ConnectionError("network dropped")
        upload(shelf, version, file)


def pointer_last(shelf, version, die_after=None):
    for n, file in enumerate(FILES):
        if n == die_after:
            raise ConnectionError("network dropped")
        upload(shelf, version, file)
    set_latest(shelf, version)


for publish in (pointer_first, pointer_last):
    shelf = Path(f"shelf-{publish.__name__}")
    shutil.rmtree(shelf, ignore_errors=True)
    pointer_last(shelf, "2.4.0")
    try:
        publish(shelf, "2.4.1", die_after=2)
    except ConnectionError as error:
        print(f"{publish.__name__:14} {error}: {customer_sees(shelf)}")
