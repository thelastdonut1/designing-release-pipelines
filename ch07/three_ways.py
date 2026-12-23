"""One upgrade, three installers, killed at every step. Is the machine whole right away? After recovery?"""
import tempfile
from pathlib import Path

from installers import V240, V241
from kill_every_step import contents, fresh, run, survey

VERSIONS = {"2.4.0": V240, "2.4.1": V241}


def app_files(version):
    return {Path(p).name: text for p, text in VERSIONS[version].items() if p.startswith("programs/larkspur/")}


def what_starts(machine: Path) -> str:
    """Follow the pointer, as the command on PATH would, and check the version it leads to."""
    home = machine / "programs/larkspur"
    version = (home / "current").read_text()
    whole = {f.name: f.read_text() for f in (home / version).iterdir()} == app_files(version)
    return version if whole else "mixed"


def survey_side_by_side():
    machine = Path(tempfile.mkdtemp()) / "machine"

    def reset():
        layout = {f"programs/larkspur/2.4.0/{name}": text for name, text in app_files("2.4.0").items()}
        fresh(machine, {**layout, "programs/larkspur/current": "2.4.0", "bin/larkspur": "programs/larkspur/current\n"})

    reset()
    total, starts, leftovers = run("side_by_side", "2.4.0", "2.4.1", machine), [], 0
    clean = contents(machine)
    for kill in range(1, total + 1):
        reset()
        run("side_by_side", "2.4.0", "2.4.1", machine, kill)
        starts.append(what_starts(machine))
        run("side_by_side", "2.4.0", "2.4.1", machine)              # run the installer again
        leftovers += contents(machine) != clean
    return total, starts, leftovers


if __name__ == "__main__":
    print(f"{'':16}{'kill points':>12}{'whole at once':>16}{'whole after recovery':>23}{'still a mixture':>18}")
    for name, engine in (("in place", "copy_over"), ("undo log", "undo_log")):
        total, at_once, after = survey(engine, "2.4.0", "2.4.1")
        good = lambda c: total - c["mixed"]
        print(f"{name:16}{total:12}{good(at_once):16}{good(after):23}{after['mixed']:18}")
    total, starts, leftovers = survey_side_by_side()
    whole = sum(s != "mixed" for s in starts)
    print(f"{'side by side':16}{total:12}{whole:16}{whole:23}{total - whole:18}")
    print("side by side: starts as", {s: starts.count(s) for s in sorted(set(starts))},
          "| untidy after running again:", leftovers)
