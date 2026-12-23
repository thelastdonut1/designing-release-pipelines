"""One state.json, and two programs that change it: the updater in the background and the program itself.

Two mistakes of our first version. Its rules are kept here, next to the ones in slots.py. Takes about ten seconds.
"""
import json, subprocess, sys, tempfile, time
from pathlib import Path

import slots


# ---- 1. both save at the same moment ---------------------------------------------------
def first_change(root: Path, **new) -> None:
    slots.save(root, {**slots.load(root), **new})


def change_now(root: Path, **new) -> None:
    with slots.changing(root) as state:
        state.update(new)


def keep_busy(root: Path, name: str, change, until: float) -> None:
    """Count in a field of our own. If the other one's work never spoils ours, we can still read our last number."""
    number = lost = failed = 0
    while time.time() < until:
        try:
            lost += number > 0 and slots.load(root)[name] != number
            change(root, **{name: number + 1})
            number += 1
        except (OSError, ValueError, KeyError):              # half a file, or its temporary name is gone
            failed += 1
    print(json.dumps([number, lost, failed]))


def both_save(rule: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        slots.save(Path(folder), slots.FRESH)
        until = str(time.time() + 4)
        busy = [subprocess.Popen([sys.executable, __file__, rule, folder, name, until], stdout=subprocess.PIPE, text=True)
                for name in ("updater", "program")]
        changes, lost, failed = (sum(column) for column in zip(*(json.loads(one.communicate()[0]) for one in busy)))
        print(f"  {rule:12}{changes:,} changes, {lost:,} undone by the other program, {failed:,} attempts that failed")


# ---- 2. the old version says that it is well, after its updater has switched to the next -------
def first_confirm(root: Path, version: str) -> None:
    state = slots.load(root)
    slots.save(root, {**state, "good": state["current"]})


def one_word_too_many(rule: str, confirm) -> None:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        slots.save(root, slots.FRESH)
        for version in ("2.4.1", "2.5.0"):
            slots.prepare(root, version, {"larkspur.py": version.encode()})
        slots.start(root, lambda slot: True)                 # 2.4.1 runs
        slots.switch(root, "2.5.0")                          # its updater is done, and 2.5.0 crashes when it starts
        confirm(root, "2.4.1")                               # and now 2.4.1 has opened a document
        starts = [slots.start(root, lambda slot: slot.name == "2.4.1") for _ in range(3)]
        print(f"  {rule:12}{', '.join(starts)}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        rule, folder, name, until = sys.argv[1:]
        keep_busy(Path(folder), name, change_now if rule == "now" else first_change, float(until))
    else:
        print("both save at the same moment, for four seconds")
        for rule in ("at first", "now"):
            both_save(rule)
        print("2.4.1 says that it is well, just after its updater has switched to 2.5.0. The next three starts:")
        one_word_too_many("at first", first_confirm)
        one_word_too_many("now", slots.confirm)
