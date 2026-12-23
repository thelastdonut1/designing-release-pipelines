"""File operations that a test can cut short, and a lock.

Set DIE_AFTER=n and the process ends, with no cleanup at all, once it has done n steps.
A step is: emptying a file, writing 64 KB of it, renaming something, or removing something.
"""
import os, shutil, time
from contextlib import contextmanager
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

PIECE = 64 * 1024
PATIENCE = 30                                         # seconds that a rename may be refused
steps_left = int(os.environ.get("DIE_AFTER", -1))


def step() -> None:
    global steps_left
    if steps_left == 0:
        os._exit(9)
    steps_left -= 1


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)    # a version may have folders inside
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


def patiently(action, *arguments):
    """On Windows a file that somebody else has open for a moment, such as a virus scanner, refuses. So ask again."""
    give_up = time.monotonic() + PATIENCE
    while True:
        try:
            return action(*arguments)
        except PermissionError:
            if time.monotonic() > give_up:
                raise                                 # not the version's fault: try again tomorrow
            time.sleep(0.2)


def rename(old: Path, new: Path) -> None:
    for folder in [old, *old.rglob("*")]:             # everything in it must be there before it gets its name
        if folder.is_dir():
            sync_folder(folder)
    patiently(os.replace, old, new)
    sync_folder(new.parent)
    step()


def remove(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)
        step()


def take_lock(file) -> bool:
    try:
        if os.name == "nt":
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


@contextmanager
def alone(path: Path, wait: bool = False):
    """True for the first one in. Whoever comes while the first is still there gets False, or waits for a turn.

    The system takes the lock away when a process ends, however it ends, so a crash can't leave it behind.
    """
    with open(path, "ab") as file:
        while not (mine := take_lock(file)) and wait:
            time.sleep(0.01)
        yield mine
