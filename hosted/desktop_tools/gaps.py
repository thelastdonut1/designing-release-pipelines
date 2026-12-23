"""For how long is there nothing to start? During upgrades we look, as often as the machine can, whether the thing that starts the program is there.

    python gaps.py inno 20                   Inno Setup's own way to write a shortcut
    python gaps.py careful.Beside 20         larkspur.iss, a shortcut that is exchanged in one step
    python gaps.py careful.Swap 20           larkspur.nsi, a folder that is exchanged in two renames
"""
import collections, importlib, os, statistics, sys, time
from larkspur import HOME, LAB, MENUS, build, clean
from processes import Running, run

module, _, kind = sys.argv[1].partition(".")
tool = getattr(importlib.import_module(module), kind) if kind else importlib.import_module(module)
LAB.mkdir(exist_ok=True)
old, new = (tool.setup(version, build(version, data=2)) for version in ("2.4.0", "2.4.1"))
upgrades = int(sys.argv[2])


def watch(what):
    """Upgrade, and look at one file all the time. Gives the milliseconds between the first and the last look that didn't find it, and the looks."""
    clean()
    assert run(tool.silently(old)) == 0 and what.exists()
    running, looks, gone, why = Running(tool.silently(new)), 0, [], collections.Counter()
    while running.process.poll() is None:
        looks += 1
        try:
            if os.stat(what).st_size:
                continue
            reason = "empty"
        except OSError as error:
            reason = {2: "not there", 3: "not there"}.get(error.winerror, f"error {error.winerror}")
        gone.append(time.perf_counter())
        why[reason] += 1
    assert running.process.returncode == 0 and what.exists()
    return (gone[-1] - gone[0]) * 1000 if gone else None, running.seconds() / looks * 1e6, why


for what in [MENUS["all users"] / "Larkspur.lnk"] + ([HOME / "larkspur.exe"] if kind == "Swap" else []):
    seen = [watch(what) for _ in range(upgrades)]
    found, reasons = [length for length, _, _ in seen if length is not None], sum((why for _, _, why in seen), collections.Counter())
    print(f"{sys.argv[1]}: {what.name}, a look every {statistics.median(pause for _, pause, _ in seen):.0f} microseconds, was missing in {len(found)} of {upgrades} upgrades"
          + (f", for {min(found):.2f} to {max(found):.2f} ms, in the middle {statistics.median(found):.2f} ms; the looks said {dict(reasons)}" if found else ""), flush=True)
clean()
