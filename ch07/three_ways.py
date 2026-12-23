"""One upgrade, three installers, killed at every step. Is the machine whole right away? After recovery?

Then the third installer runs on a machine that has the same version already, because people run an installer twice.
"""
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
    folder = (home / "current").read_text()
    version = folder.removesuffix("-again")
    files = {f.name: f.read_text() for f in (home / folder).glob("*")}        # none if the folder is gone
    return version if files == app_files(version) else "mixed"


def survey_side_by_side(engine="side_by_side", start="2.4.0", end="2.4.1"):
    machine = Path(tempfile.mkdtemp()) / "machine"

    def reset():
        layout = {f"programs/larkspur/{start}/{name}": text for name, text in app_files(start).items()}
        fresh(machine, {**layout, "programs/larkspur/current": start, "bin/larkspur": "programs/larkspur/current\n"})

    reset()
    total, starts, leftovers = run(engine, start, end, machine), [], 0
    assert what_starts(machine) == end
    clean = contents(machine)
    for kill in range(1, total + 1):
        reset()
        run(engine, start, end, machine, kill)
        starts.append(what_starts(machine))
        run(engine, start, end, machine)                            # run the installer again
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

    print("\n2.4.1 is in use, and its installer runs once more")
    print(f"{'':26}{'kill points':>12}{'whole at once':>16}{'broken':>9}")
    for name, engine in (("always into 2.4.1", "side_by_side_careless"), ("never into the one in use", "side_by_side")):
        total, starts, leftovers = survey_side_by_side(engine, "2.4.1", "2.4.1")
        print(f"{name:26}{total:12}{total - starts.count('mixed'):16}{starts.count('mixed'):9}")
        assert not leftovers
