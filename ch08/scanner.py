"""A virus scanner has just opened the new version when the updater wants to rename it. On Windows that rename fails.

On Windows this holds a real file open in the new folder. Elsewhere such a rename succeeds, so there the refusal is played by
a stand-in for os.replace. Either way the scanner lets go after two seconds.
"""
import os, tempfile, threading, time
from pathlib import Path

import disk, slots

real, released = os.replace, threading.Event()


def refused_while_scanned(old, new) -> None:
    if os.name != "nt" and Path(old).is_dir() and not released.is_set():
        raise PermissionError(13, "Access is denied", str(old))
    real(old, new)


def scan(staging: Path) -> None:
    while not (staging / "larkspur.exe").exists():
        time.sleep(0.01)
    with open(staging / "larkspur.exe", "rb"):
        time.sleep(2)
    released.set()


os.replace = refused_while_scanned
for patience in (0, 30):
    disk.PATIENCE = patience
    released.clear()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        slots.save(root, slots.FRESH)
        threading.Thread(target=scan, args=(root / "staging",)).start()
        began = time.monotonic()
        try:
            slots.prepare(root, "2.5.0", {"larkspur.exe": b"2.5.0" * 100_000, "words.db": b"w" * 5_000_000})
            said = "slot complete"
        except PermissionError:
            said = "couldn't install, will try again"
        print(f"patience {patience:2} s: {said} after {time.monotonic() - began:.0f} s, failed {slots.load(root)['failed'] or 'none'}")
        released.wait()
