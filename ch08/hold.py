"""2.5.0 arrives at a factory on Monday and may be switched on Sunday. What does the machine lose?"""
import os, tempfile, time
from pathlib import Path

import slots

MB = 1_000_000


def release(version: str) -> dict[str, bytes]:
    """300 MB that can't be compressed, a little different for each version."""
    return {name: version.encode() + os.urandom(100 * MB) for name in ("larkspur.exe", "engine.dll", "words.db")}


def timed(action, *args) -> float:
    began = time.perf_counter()
    action(*args)
    return time.perf_counter() - began


def ask(day: str, root: Path, version: str) -> bool:
    began = time.perf_counter()
    yes = slots.is_allowed(root, version)
    print(f"{day:10} may we switch to {version}?  {'yes' if yes else 'no':4} "
          f"(checked the files in {time.perf_counter() - began:.1f} s)")
    return yes


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    slots.save(root, slots.FRESH)
    new = release("2.5.0")
    announced = slots.digest(new)                        # stands in the signed manifest
    print(f"Monday     2.5.0 is complete in its slot, after {timed(slots.prepare, root, '2.5.0', new):.1f} s of writing")
    ask("Monday", root, "2.5.0")

    slots.allow(root, announced)
    print("Tuesday    the site says yes to 2.5.0, for Sunday")

    slots.prepare(root, "2.5.1", release("2.5.1"))
    print("Thursday   2.5.1 is complete in its slot too")
    ask("Sunday", root, "2.5.1")
    if ask("Sunday", root, "2.5.0"):
        print(f"Sunday     switched in {1000 * timed(slots.switch, root, '2.5.0'):.0f} ms, "
              f"the next start runs {slots.load(root)['current']}")

    with open(root / "2.5.0" / "words.db", "r+b") as file:
        file.write(b"X")
    print("\nThe same Sunday, if one byte of 2.5.0 had changed on the disk since Tuesday")
    ask("Sunday", root, "2.5.0")
