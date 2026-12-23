"""Three small installers for a made-up program, Larkspur. Each one takes the same machine from one state to another.

    copy_over     change files in place and hope
    undo_log      write down how to go back before every change; recover() goes back
    side_by_side  put the new version in its own folder, then move one pointer

The "machine" is a folder: programs, a PATH folder (bin), registered services, and a registry with uninstall
records. It also holds things that belong to other programs, which nobody may touch.

Every file operation calls tick() first. Set KILL_AT=n and the process dies there, with no clean-up of any kind.
"""
import json, os, sys
from pathlib import Path

V240 = {
    "programs/larkspur/larkspur.py": 'from engine import draw\nprint("larkspur 2.4.0:", draw("hello"))\n',
    "programs/larkspur/engine.py": "def draw(text):\n    return text.upper()\n",
    "programs/larkspur/legacy.py": "# reads files written by version 1\n",
    "bin/larkspur": "programs/larkspur/larkspur.py\n",
    "services/larkspur-sync": "larkspur --sync, every 60 minutes\n",
    "registry/larkspur.json": '{"name": "Larkspur", "version": "2.4.0"}\n',
}
V241 = {
    "programs/larkspur/larkspur.py": "from engine import draw\nfrom theme import DARK\n"
                                     'print("larkspur 2.4.1:", draw("hello", DARK))\n',
    "programs/larkspur/engine.py": "def draw(text, theme):\n    return theme + text.upper()\n",
    "programs/larkspur/theme.py": 'DARK = "* "\n',
    "bin/larkspur": "programs/larkspur/larkspur.py\n",
    "services/larkspur-sync": "larkspur --sync, every 15 minutes\n",
    "registry/larkspur.json": '{"name": "Larkspur", "version": "2.4.1"}\n',
}
OTHERS = {"bin/other-tool": "not ours\n", "services/clock": "not ours\n", "registry/other.json": "{}\n",
          "programs/other/other.py": "# not ours\n"}


# ---- the only operations that touch the disk ------------------------------------------------------------
steps, kill_at = 0, int(os.environ.get("KILL_AT", 0))


def tick():
    global steps
    steps += 1
    if steps == kill_at:
        os._exit(137)                              # like kill -9: no finally blocks, no exit handlers


def write(path: Path, text: str, mode="w"):
    """Two halves, so that the process can die with a file half written."""
    tick()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode, encoding="utf-8", newline="") as f:
        f.write(text[:len(text) // 2])
        f.flush()
        tick()
        f.write(text[len(text) // 2:])
        f.flush()
        os.fsync(f.fileno())                       # a power cut must not lose what we already relied on


def remove(path: Path):
    """Delete a file if it is there, and then any folders that this leaves empty."""
    tick()
    path.unlink(missing_ok=True)
    for folder in path.parents:
        tick()
        try:
            folder.rmdir()                         # only works on an empty folder
        except FileNotFoundError:
            continue                               # an earlier attempt got this far
        except OSError:
            break


def replace(new: Path, old: Path):
    tick()
    os.replace(new, old)                           # one rename: before it, the old file; after it, the new one


def clear(folder: Path):
    """Delete a folder of plain files. The empty folder may be all that is left of an earlier attempt."""
    for file in sorted(folder.glob("*")):
        remove(file)
    if folder.exists():
        tick()
        folder.rmdir()


# ---- what has to change ---------------------------------------------------------------------------------
def make_plan(before: dict, after: dict) -> list:
    """[(path, new text)], or (path, None) to delete. Install, upgrade and uninstall are all plans."""
    writes = [(path, text) for path, text in after.items() if before.get(path) != text]
    return writes + [(path, None) for path in before if path not in after]


def change(target: Path, text):
    if text is None:
        remove(target)
    else:
        write(target, text)


# ---- 1. in place ----------------------------------------------------------------------------------------
def copy_over(machine: Path, plan: list):
    for path, text in plan:
        change(machine / path, text)


# ---- 2. with an undo log --------------------------------------------------------------------------------
def undo_log(machine: Path, plan: list):
    recover(machine)                                      # finish what an earlier run left
    log, saved = machine / "undo.log", machine / "undo"
    for n, (path, text) in enumerate(plan):
        target, old = machine / path, None
        if target.exists():
            old = str(n)
            write(saved / old, target.read_text())        # 1. keep the old bytes
        write(log, json.dumps([path, old]) + "\n", "a")   # 2. write down how to go back
        change(target, text)                              # 3. only now touch the machine
    remove(log)                                           # the commit
    clear(saved)


def recover(machine: Path):
    log, saved = machine / "undo.log", machine / "undo"
    for path, old in reversed(entries(log)):
        if old is None:
            remove(machine / path)                          # it wasn't there before
        else:
            write(machine / path, (saved / old).read_text())
    remove(log)
    clear(saved)


def entries(log: Path) -> list:
    lines = log.read_text().split("\n") if log.exists() else []
    return [json.loads(line) for line in lines[:-1]]        # an unfinished last line describes nothing yet


def undo_log_late(machine: Path, plan: list):
    """The same installer with steps 2 and 3 swapped. One line has moved."""
    recover(machine)
    log, saved = machine / "undo.log", machine / "undo"
    for n, (path, text) in enumerate(plan):
        target, old = machine / path, None
        if target.exists():
            old = str(n)
            write(saved / old, target.read_text())
        change(target, text)
        write(log, json.dumps([path, old]) + "\n", "a")
    remove(log)
    clear(saved)


# ---- 3. next to the old version -------------------------------------------------------------------------
def side_by_side(machine: Path, files: dict, version: str):
    """Everything on PATH or in the registry names programs/larkspur/current, never a version."""
    home = machine / "programs/larkspur"
    current = home / "current"
    in_use = current.read_text() if current.exists() else ""
    folder = home / (version if in_use != version else version + "-again")
    clear(folder)                                         # an earlier attempt, never in use
    for path, text in files.items():
        if path.startswith("programs/larkspur/"):
            write(folder / Path(path).name, text)
    write(home / "current.new", folder.name)
    replace(home / "current.new", current)                # the commit


def side_by_side_careless(machine: Path, files: dict, version: str):
    """An earlier version of these lines. It never asks whether the folder that it empties is in use."""
    home = machine / "programs/larkspur"
    clear(home / version)                                 # left by an earlier attempt
    for path, text in files.items():
        if path.startswith("programs/larkspur/"):
            write(home / version / Path(path).name, text)
    write(home / "current.new", version)
    replace(home / "current.new", home / "current")       # the commit


if __name__ == "__main__":
    engine, start, end, machine = sys.argv[1:5]
    states, root = {"none": {}, "2.4.0": V240, "2.4.1": V241}, Path(machine)
    if engine == "recover":
        recover(root)
    elif engine.startswith("side_by_side"):
        globals()[engine](root, states[end], end)
    else:
        globals()[engine](root, make_plan(states[start], states[end]))
    print(steps)
