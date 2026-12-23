"""2.5.0 works but takes two seconds to start, and somebody clicks three times. Is it still there afterward?

The first version of start() counted every click. Its rule is kept here, next to the new one.
"""
import tempfile, threading, time
from pathlib import Path

import slots


def first_start(root: Path, run) -> str:
    state = slots.load(root)
    if state["current"] != state["good"]:
        if state["tries"] == 0:
            state["failed"].append(state["current"])
            state["current"] = state["good"]
        else:
            state["tries"] -= 1
        slots.save(root, state)
    version = state["current"]
    return f"{version} {'is running' if run(root / version) else 'did not start'}"


def slow_program(folder: Path) -> bool:
    time.sleep(2)
    return True


for name, start in (("counting every click", first_start), ("counting starts that have ended", slots.start)):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        slots.save(root, slots.FRESH)
        for version in ("2.4.1", "2.5.0"):
            slots.prepare(root, version, {"larkspur.py": version.encode()})
        slots.switch(root, "2.5.0")
        clicks = [threading.Thread(target=start, args=(root, slow_program)) for _ in range(3)]
        for click in clicks:
            click.start()
            time.sleep(0.3)
        for click in clicks:
            click.join()
        state = slots.load(root)
        print(f"{name:33}next start {state['current']}, tries left {state['tries']}, failed {state['failed'] or 'none'}")
