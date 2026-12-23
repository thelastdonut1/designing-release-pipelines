"""Kill release.py at every dangerous moment, run it again, and look at what the world ended up with.

    python kill_test.py            four ways of keeping the record, one kill each
    python kill_test.py --twice    the best way only, and kill the second run at every moment too
    python kill_test.py --swap     the best way only: put another build in the first one's place, or take it away
"""
import collections, pathlib, shutil, subprocess, sys, tempfile

SCRIPT = pathlib.Path(__file__).with_name("release.py")
FILE = "larkspur-2.4.1.zip"


def run(world, *args):
    return subprocess.run([sys.executable, str(SCRIPT), str(world), *args], capture_output=True, text=True)


def verdict(world, last):
    """What a customer, and then the team, would say about the result."""
    if last.returncode:
        return "stuck"
    there = {
        "upload": (world / "registry" / FILE).exists(),
        "page": (world / "page" / FILE).exists(),
        "latest": (world / "latest.json").exists(),
        "announce": any((world / "outbox").iterdir()),
    }
    if not all(there.values()):
        return "step missing"
    if (world / "registry" / FILE).read_bytes() != (world / "page" / FILE).read_bytes():
        return "two builds"
    if len(list((world / "outbox").iterdir())) > 1:
        return "sent twice"
    return "right"


def finish(world, policy, *args):
    """Run it again. If it asks whether the mail went out, look, and answer. Returns (last run, asked?)"""
    last = run(world, "--record", policy, *args)
    if last.returncode != 3:
        return last, False
    sent = "yes" if any((world / "outbox").iterdir()) else "no"
    return run(world, "--record", policy, "--answer", sent, *args), True


def kill_everywhere(policy):
    results, asked = collections.Counter(), 0
    with tempfile.TemporaryDirectory() as tmp:
        clean = run(pathlib.Path(tmp) / "clean", "--record", policy, "--count")
        moments = int(clean.stdout.split()[-1])
        for n in range(1, moments + 1):
            world = pathlib.Path(tmp) / str(n)
            killed = run(world, "--record", policy, "--die", str(n))
            assert killed.returncode not in (0, 1, 3), killed
            last, question = finish(world, policy)
            asked += question
            results[verdict(world, last)] += 1
    return moments, results, asked


def kill_twice(policy):
    results = collections.Counter()
    with tempfile.TemporaryDirectory() as tmp:
        for n in range(1, 21):
            once = pathlib.Path(tmp) / str(n)
            run(once, "--record", policy, "--die", str(n))
            for m in range(1, 23):                         # up to 20 moments, and 2 more if a line needs repair
                world = pathlib.Path(tmp) / f"{n}-{m}"
                shutil.copytree(once, world)
                killed, _ = finish(world, policy, "--die", str(m))
                if killed.returncode == 0:                 # it finished before reaching the m-th moment
                    break
                last, _ = finish(world, policy)
                results[verdict(world, last)] += 1
    return results


def swap(change):
    """Between two runs, something happens to the built file. The record knows its hash, so the second run stops."""
    with tempfile.TemporaryDirectory() as tmp:
        world = pathlib.Path(tmp) / "world"
        run(world, "--die", "9")                           # the upload is done, the page isn't
        change(world / "work" / FILE)
        last = run(world)
        assert not any((world / "page").iterdir()), "it went on with a file that nobody released"
        return (last.stdout + last.stderr).splitlines()[-1]


if __name__ == "__main__":
    if "--swap" in sys.argv:
        print("swapped:", swap(lambda file: file.write_text("larkspur 2.4.1, built a second time")))
        print("missing:", swap(lambda file: file.unlink()))
        sys.exit()
    if "--twice" in sys.argv:
        print("killed twice:", dict(kill_twice("both")))
        sys.exit()
    kinds = ["right", "stuck", "step missing", "sent twice"]
    print(f"{'record is written':<20}{'kills':>6}" + "".join(f"{k:>14}" for k in kinds) + f"{'asked':>8}")
    names = {"none": "not at all", "before": "before the step", "after": "after the step", "both": "before and after"}
    for policy, name in names.items():
        moments, results, asked = kill_everywhere(policy)
        assert sum(results[k] for k in kinds) == moments, results
        print(f"{name:<20}{moments:>6}" + "".join(f"{results[k]:>14}" for k in kinds) + f"{asked:>8}")
