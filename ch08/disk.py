"""Three file operations that a test can cut short.

Set DIE_AFTER=n and the process ends, with no cleanup at all, once it has done n steps.
A step is: emptying a file, writing 64 KB of it, renaming something, or removing something.
"""
import os, shutil
from pathlib import Path

PIECE = 64 * 1024
steps_left = int(os.environ.get("DIE_AFTER", -1))


def step() -> None:
    global steps_left
    if steps_left == 0:
        os._exit(9)
    steps_left -= 1


def write(path: Path, data: bytes) -> None:
    with open(path, "wb", buffering=0) as file:       # opening it for writing empties it
        step()
        for start in range(0, len(data), PIECE):
            file.write(data[start:start + PIECE])
            step()
        os.fsync(file.fileno())                       # wait until it is really on the disk


def sync_folder(folder: Path) -> None:
    """Wait until the names in this folder are on the disk. Syncing a file doesn't promise that."""
    if os.name == "posix":                            # Windows has no folder handle to sync
        handle = os.open(folder, os.O_RDONLY)
        os.fsync(handle)
        os.close(handle)


def rename(old: Path, new: Path) -> None:
    if old.is_dir():
        sync_folder(old)                              # its files must be there before it gets its name
    os.replace(old, new)
    sync_folder(new.parent)
    step()


def remove(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)
        step()
