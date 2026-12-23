"""Ship 2.5.0, which crashes when it starts, to a copy of 2.4.1. Then ship 2.5.1, which works."""
import json, subprocess, sys, tempfile
from pathlib import Path

import slots

PROGRAMS = {"2.4.1": "print('hello')", "2.5.0": "import engine2", "2.5.1": "print('hello')"}


def files(version: str) -> dict[str, bytes]:
    return {"larkspur.py": PROGRAMS[version].encode()}


def run(folder: Path) -> bool:
    """Start the program. Here "healthy" means that it says hello and exits cleanly."""
    done = subprocess.run([sys.executable, folder / "larkspur.py"], capture_output=True, text=True)
    return done.returncode == 0 and done.stdout == "hello\n"


def check_for_update(root: Path, offered: str) -> str:
    state = slots.load(root)
    if offered == state["current"]:
        return f"{offered}, which we run already"
    if offered in state["failed"]:
        return f"{offered}, which failed here: skip"
    slots.prepare(root, offered, files(offered))
    slots.switch(root, offered)
    return f"{offered}, installed on trial"


def show(event: str, root: Path) -> None:
    state = slots.load(root)
    print(f"{event:42} current {state['current']}  good {state['good']}  tries {state['tries']}")


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    slots.save(root, slots.FRESH)
    slots.prepare(root, "2.4.1", files("2.4.1"))
    for offered in ("2.5.0", "2.5.0", "2.5.1"):
        show("offered " + check_for_update(root, offered), root)
        for _ in range(3):
            result = slots.start(root, run)
            show("  start: " + result, root)
            if result.endswith("is running"):
                slots.confirm(root, offered)
                break
    slots.clean(root)
    show("  confirmed, old slot removed", root)
    print("state.json", json.dumps(slots.load(root)))
    print("folders   ", sorted(p.name for p in root.iterdir() if p.is_dir()))
