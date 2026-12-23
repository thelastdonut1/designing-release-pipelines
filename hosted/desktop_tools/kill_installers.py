"""Kill a real installer at many moments, and look at what the machine has afterwards.

    python kill_installers.py inno 40
    python kill_installers.py nsis 40

The kills are spread evenly over the time that one installation takes. A kill ends the installer and everything it has started.
"""
import collections, importlib, os, statistics, sys, tempfile, time
from pathlib import Path
from larkspur import HOME, LAB, build, clean, files_there, left_over, machine, records, says
from processes import Running, run

LAB.mkdir(exist_ok=True)
tool = importlib.import_module(sys.argv[1])
kills = int(sys.argv[2]) if len(sys.argv) > 2 else 40
old, new = (tool.setup(version, build(version, data=8)) for version in ("2.4.0", "2.4.1"))
temporary = Path(tempfile.gettempdir())


def install(package):
    code = run(tool.silently(package))
    assert code == 0, code


def in_temp() -> set:
    return {p.name for p in temporary.iterdir() if p.name.startswith(("is-", "ns", "~ns"))}


def killed(package, moment: float):
    running = Running(tool.silently(package))
    time.sleep(max(0, moment - running.seconds()))
    if running.wait(0) is not None and not running.ids():
        return False                                           # too late, it was already done
    running.kill_all()
    time.sleep(0.2)
    return True


def kind(line: str) -> str:
    return {before: "all 2.4.0", after: "all 2.4.1"}.get(line, "a mixture")


clean()
install(old)
before = machine()
took = []
for _ in range(3):
    clean(), install(old), install(new)
    took.append(run.seconds)
after, length = machine(), statistics.median(took)
print(f"# {tool.COMPILER.name}: an upgrade takes {length:.2f} s\nbefore: {before}\nafter:  {after}\n")

print("## Killed in the middle of an upgrade, then started again")
count, starts, leftovers, at_real_names, rows = collections.Counter(), collections.Counter(), 0, 0, []
temp_before = in_temp()
for n in range(kills):
    moment = length * (n + 0.5) / kills
    clean(), install(old)
    in_time = killed(new, moment)
    line, left = machine(), left_over()
    first = kind(line)
    program = says()
    starts[f"{first}: {program}, on record {records()[0][2] if records() else 'nothing'}"] += 1
    count["straight after the kill", first] += 1
    at_real_names += "first " in line or "then zeros" in line or "empty" in line
    install(new)
    second = machine()
    count["after running it again", kind(second)] += 1
    leftovers += bool(left_over())
    print(f"{moment:6.2f} s {'' if in_time else '(too late) '}{first:10} {line}" + (f" | left over: {', '.join(left)}" if left else "") +
          ("" if second == after else f"\n         AGAIN: {second}"), flush=True)
print()
for (when, what), number in sorted(count.items()):
    print(f"{number:3} of {kills} {when}: {what}")
print(f"{at_real_names:3} of {kills} left a file cut off under its real name")
print(f"{leftovers:3} of {kills} still had temporary files in the program's folder after running it again")
print(f"{len(in_temp() - temp_before):3} new entries in {temporary}")
print("\nstarting the program straight after the kill:")
for text, number in starts.most_common():
    print(f"{number:3} times  {text}")

print("\n## A first installation killed, started again, and removed")
clean()
took = []
for _ in range(3):
    clean(), install(old)
    took.append(run.seconds)
length, count = statistics.median(took), collections.Counter()
for n in range(kills // 2):
    moment = length * (n + 0.5) / (kills // 2)
    clean()
    killed(old, moment)
    there, listed = [k for k, v in files_there().items()], bool(records())
    count[f"after the kill: files {'there' if there else 'none'}, in the list of installed programs: {'yes' if listed else 'no'}"] += 1
    install(old)
    whole = machine() == before
    remover = max(HOME.glob("unins*.exe"), key=lambda p: p.name)
    code = run(f'"{remover}" {tool.SILENT}')
    for _ in range(50):                                        # both tools' uninstallers go on for a moment after they have reported back
        if not remover.exists():
            break
        time.sleep(0.2)
    time.sleep(1)
    rest = files_there()
    count["after running it again: whole" if whole else "after running it again: NOT whole"] += 1
    count["after the uninstaller: nothing left" if not rest else "after the uninstaller: files left"] += 1
    print(f"{moment:6.2f} s  after the kill {len(there):2} files; after the uninstaller (exit code {code}) left: {rest or 'nothing'}", flush=True)
for text, number in sorted(count.items()):
    print(f"{number:3} of {kills // 2} {text}")

print("\n## Only the process that we started is killed, not its children")
clean(), install(old)
running = Running(tool.silently(new))
time.sleep(length * 0.4)
running.kill_only_the_first()
print("straight after:", machine())
ended = running.wait_for_all(60)
print(f"a minute later at most ({running.seconds():.1f} s, all processes ended: {ended}):", machine())
