"""Kill a real installer at many moments, and look at what the machine has afterwards.

    python kill_installers.py inno 40                 or nsis: a script with the tool's defaults
    python kill_installers.py careful.Beside 40       larkspur.iss, a folder for each version
    python kill_installers.py careful.Swap 40         larkspur.nsi, two renames
    python kill_installers.py inno 40 first ignoreversion        only first installations, with a flag for all files

First we watch an installation, to learn when it makes its first change and its last. The kills are spread evenly over the time
between the two. A kill ends the installer and everything that it has started, and none of them gets a chance to clean up.
"""
import collections, importlib, os, statistics, sys, tempfile, time
from pathlib import Path
import larkspur
from larkspur import HOME, LAB, build, clean, files_there, records
from processes import Running, run

LAB.mkdir(exist_ok=True)
module, _, kind = sys.argv[1].partition(".")
tool = getattr(importlib.import_module(module), kind) if kind else importlib.import_module(module)
machine, says, left_over = (getattr(tool, name, getattr(larkspur, name)) for name in ("machine", "says", "left_over"))
kills = int(sys.argv[2]) if len(sys.argv) > 2 else 40
part = sys.argv[3] if len(sys.argv) > 3 else "all"
defaults = {"inno": {"directives": {"Compression": "lzma2/max"}}}.get(sys.argv[1], {})      # what the tool does if nobody says anything
if len(sys.argv) > 4:
    defaults["flags"] = sys.argv[4]
old, new = (tool.setup(version, build(version, data=8), **defaults) for version in ("2.4.0", "2.4.1"))
temporary = Path(tempfile.gettempdir())


def install(package):
    code = run(tool.silently(package))
    assert code == 0, code


def folder_now():
    """Names, sizes and dates from the folders' own lists, without opening a file."""
    found, folders = [], [HOME] + [HOME.with_name("Larkspur.setup-" + name) for name in ("new", "ready", "old")]
    while folders:
        try:
            for entry in os.scandir(folders.pop()):
                if entry.is_dir():
                    folders.append(entry.path)
                found.append((entry.path, entry.stat().st_size, entry.stat().st_mtime_ns))
        except OSError:
            pass
    return sorted(found)


def watch(package) -> tuple:
    """When does it change the folder first, when has the last change been made, and when is it done?"""
    running, was, first, last = Running(tool.silently(package)), (folder_now(), records()), None, None
    while running.ids():
        now = folder_now(), records()
        if now != was:
            first, last, was = first or running.seconds(), running.seconds(), now
        time.sleep(0.002)
    return first, last, running.seconds()


def middle_of_three(prepare, package) -> tuple:
    seen = []
    for _ in range(3):
        prepare()
        seen.append(watch(package))
    return tuple(statistics.median(column) for column in zip(*seen))


def moments(first: float, last: float, number: int) -> list:
    return [first + (last - first) * (n + 0.5) / number for n in range(number)]


def killed(package, moment: float) -> bool:
    running = Running(tool.silently(package))
    time.sleep(max(0, moment - running.seconds()))
    in_time = bool(running.ids())
    if in_time:
        running.kill_all()
    time.sleep(0.2)
    return in_time


def in_temp() -> set:
    return {p.name for p in temporary.iterdir() if p.name.startswith(("is-", "ns", "~ns"))}


def with_old():
    clean(), install(old)


with_old()
before = machine()


def an_upgrade():
    first, last, end = middle_of_three(with_old, new)
    after = machine()
    print(f"# {tool.COMPILER.name}: an upgrade changes the folder first after {first:.2f} s, last after {last:.2f} s, and ends after {end:.2f} s")
    print(f"before: {before}\nafter:  {after}\n\n## Killed in the middle of an upgrade, then started again")

    count, starts, leftovers, cut, too_late = collections.Counter(), collections.Counter(), 0, 0, 0
    temp_before = in_temp()
    for moment in moments(first, last, kills):
        with_old()
        too_late += not killed(new, moment)
        line, left, program = machine(), left_over(), says()
        kind = {before: "all 2.4.0", after: "all 2.4.1"}.get(line, "a mixture")
        count["straight after the kill", kind] += 1
        starts[f"{kind}: {program}, on record {records()[0][2] if records() else 'nothing'}, in the menu: {'yes' if larkspur.shortcuts() else 'NO'}"] += 1
        cut += any(word in line for word in ("first ", "then zeros", "empty"))
        install(new)
        second = machine()
        count["after running it again", "all 2.4.1" if second == after else "NOT all 2.4.1"] += 1
        leftovers += bool(left_over())
        print(f"{moment:6.2f} s {kind:10} {line}" + (f" | left over: {', '.join(left)}" if left else "") +
              ("" if second == after else f"\n         AGAIN: {second}"), flush=True)
    print()
    for (when, what), number in sorted(count.items()):
        print(f"{number:3} of {kills} {when}: {what}")
    print(f"{cut:3} of {kills} left a file cut off under its real name")
    print(f"{leftovers:3} of {kills} still had temporary files in the program's folder after running it again")
    print(f"{too_late:3} of {kills} came too late")
    print(f"{len(in_temp() - temp_before):3} new entries in {temporary}")
    print("\nstarting the program straight after the kill:")
    for text, number in starts.most_common():
        print(f"{number:3} times  {text}")


def a_first_installation():
    print("\n## A first installation killed, started again, and removed")
    first, last, end = middle_of_three(clean, old)
    count = collections.Counter()
    for moment in moments(first, last, kills // 2):
        clean()
        killed(old, moment)
        there, listed = files_there(), bool(records())
        count[f"after the kill: files {'there' if there else 'none'}, in the list of installed programs: {'yes' if listed else 'no'}"] += 1
        install(old)
        count["after running it again: " + ("whole" if machine() == before else "NOT whole")] += 1
        remover = max(HOME.glob("unins*.exe"), key=lambda p: p.name)
        code = run(f'"{remover}" {tool.SILENT}')
        for _ in range(50):                                        # both tools' uninstallers go on for a moment after they have reported back
            if not remover.exists():
                break
            time.sleep(0.2)
        time.sleep(1)
        rest = files_there()
        count["after the uninstaller: " + ("files left" if rest else "nothing left")] += 1
        print(f"{moment:6.2f} s  after the kill {len(there):2} files; after the uninstaller (exit code {code}) left: {rest or 'nothing'}", flush=True)
    for text, number in sorted(count.items()):
        print(f"{number:3} of {kills // 2} {text}")


def only_the_first_process():
    print("\n## Only the process that we started is killed, not its children")
    with_old()
    first, last, end = middle_of_three(with_old, new)
    with_old()
    running = Running(tool.silently(new))
    time.sleep((first + last) / 2)
    others = len(running.ids()) - 1
    running.kill_only_the_first()
    print(f"straight after ({others} other processes): {machine()}")
    ended = running.wait_for_all(60)
    print(f"{running.seconds():.1f} s after the start, when all processes had ended: {machine()}" if ended else "still running after a minute")


for name, test in (("upgrade", an_upgrade), ("first", a_first_installation), ("process", only_the_first_process)):
    if part in ("all", name):
        test()
