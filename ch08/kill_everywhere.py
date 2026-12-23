"""Install 2.5.0 over 2.4.1 with three updaters, and kill each one at every step it takes.

python kill_everywhere.py              runs the whole experiment
python kill_everywhere.py overwrite D  updates folder D once (this is the process that gets killed)
"""
import collections, os, subprocess, sys, tempfile
from pathlib import Path

import slots
from disk import rename, write

SIZES = {"larkspur.exe": 400_000, "engine.dll": 250_000, "words.db": 150_000}


def release(version: str) -> dict[str, bytes]:
    return {name: f"{name} {version} ".encode().ljust(size, version[-1].encode())
            for name, size in SIZES.items()}


OLD, NEW = release("2.4.1"), release("2.5.0")


def overwrite(app: Path, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        write(app / name, data)


def rename_each(app: Path, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        write(app / f"{name}.new", data)
        rename(app / f"{name}.new", app / name)


def update(how: str, root: Path) -> None:
    if how == "slots":
        slots.prepare(root, "2.5.0", NEW)
        slots.switch(root, "2.5.0")
    else:
        globals()[how](root / "app", NEW)


def fresh_install(how: str, root: Path) -> None:
    folder = root / ("2.4.1" if how == "slots" else "app")
    folder.mkdir()
    for name, data in OLD.items():
        (folder / name).write_bytes(data)
    if how == "slots":
        slots.save(root, slots.FRESH)


def what_would_start(how: str, root: Path) -> str:
    folder = root / (slots.load(root)["current"] if how == "slots" else "app")
    found = {name: (folder / name).read_bytes() for name in SIZES}
    if found in (OLD, NEW):
        return "old" if found == OLD else "new"
    whole = all(found[name] in (OLD[name], NEW[name]) for name in SIZES)
    return "mixed" if whole else "torn"


def experiment(how: str) -> None:
    killed, retried, kills = collections.Counter(), collections.Counter(), 0
    while True:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            fresh_install(how, root)
            command = [sys.executable, __file__, how, folder]
            if subprocess.run(command, env={**os.environ, "DIE_AFTER": str(kills)}).returncode == 0:
                break                                    # it got to the end before the kill
            killed[what_would_start(how, root)] += 1
            subprocess.run(command, check=True)          # the same update once more, undisturbed
            retried[what_would_start(how, root)] += 1
        kills += 1
    print(f"{how:12}{kills:5}", *(f"{killed[kind]:7}" for kind in ("old", "new", "mixed", "torn")))
    assert retried == {"new": kills}


if __name__ == "__main__":
    if len(sys.argv) == 3:
        update(sys.argv[1], Path(sys.argv[2]))
    else:
        print(f"{'':12}{'kills':>5}     old     new   mixed    torn")
        for updater in ("overwrite", "rename_each", "slots"):
            experiment(updater)
