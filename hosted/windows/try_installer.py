"""Install, repair, upgrade, break and remove a made-up product with the real Windows Installer.

    python try_installer.py            needs an administrator, on a machine that you are going to throw away

Every line that begins "as expected" or "SURPRISE" was compared with an answer written down before the first run.
"""
import ctypes, os, platform, re, subprocess, time, winreg
from pathlib import Path
import msi
from larkspur import (ACTIONS, DIARY, HOME, LAB, PROGRAM, UNINSTALL, check, clean, compile_program, edit_settings,
                      kept_copy, look, machine, msiexec, package, product_code, quote, records, state, surprises, whole)
import larkspur

DEFERRED, ROLLBACK, IMMEDIATE = 3106, 3362, 34                    # a command line; the first two run as the system
FAIL = ("Fail", DEFERRED, "cmd.exe /c exit 1", 6490, "NOT REMOVE")
OTHER = msi.new_guid()                                            # the upgrade code of a product that isn't Larkspur


def write_line(text, file=ACTIONS):
    return f'cmd.exe /c "echo {text}>>{file}"'


def notes(file) -> str:
    return " / ".join(file.read_text().split("\n")[:-1]).strip() if file.exists() else "-"


def title(text):
    print(f"\n## {text}", flush=True)


print(platform.platform(), "| Windows Installer", end=" ")
print(subprocess.run(["powershell", "-NoProfile", "-c", "(Get-Item $env:WINDIR\\System32\\msi.dll).VersionInfo.FileVersionRaw.ToString()"],
                     capture_output=True, text=True).stdout.strip())
LAB.mkdir(exist_ok=True)
clean()
p240, p241 = package("2.4.0"), package("2.4.1")

# ----------------------------------------------------------------------------------------------------------------------
title("1. Install, repair, remove")
check("a first installation", (0, whole("2.4.0")), (msiexec("/i", p240), machine()))
text = larkspur.latest_log.read_text(encoding="utf-16", errors="replace")
script, planned = text.index("Running Script:"), text.index("Doing action: InstallFiles")
check("the steps are planned first and carried out later", (True, True),
      (planned < script, "Executing op:" not in text[:script]))
quote(r"^\(s\) (Doing action: Install(Initialize|Files|Finalize)|Running Script|Executing op: FileCopy)", 6)
code = product_code(p240)
with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL + "\\" + code) as key:
    print("        uninstall record:", UNINSTALL + "\\" + code)
    for n in range(winreg.QueryInfoKey(key)[1]):
        name, value, _ = winreg.EnumValue(key, n)
        if value not in ("", 0):
            print(f"            {name} = {value}")
kept = kept_copy(code)
check("the engine keeps the package's database", True, kept.exists())
print(f"        {kept}: {kept.stat().st_size:,} bytes; the package: {p240.stat().st_size:,} bytes; same bytes:",
      kept.read_bytes() == p240.read_bytes())

(HOME / "larkspur.exe").unlink()
(HOME / "help.txt").unlink()
check("repair brings back two deleted files", (0, whole("2.4.0")), (msiexec("/f", code), machine()))
edit_settings()
check("repair leaves changed settings alone", (0, state("2.4.0", "2.4.0", "the customer's", "2.4.0", 1)), (msiexec("/f", code), machine()))
quote(r"File: .*settings\.ini", 2)
look("repair with /fa, which means every file", (msiexec("/fa", code), machine()))

(HOME / "larkspur.exe").unlink()
away = p240.with_suffix(".away")
p240.rename(away)
check("repair needs the package that the customer had", (True, "-"), (msiexec("/f", code) != 0, larkspur.say_version()))
look("  its exit code", msiexec("/f", code))
quote(r"^Error \d+|SOURCEMGMT: Failed|MainEngineThread is returning", 4)
away.rename(p240)
check("and works again when that file is back", (0, whole("2.4.0")), (msiexec("/f", code), machine()))
edit_settings()
(HOME / "notes.txt").write_text("the customer's own file\n")
check("uninstall: ours goes, even the changed settings", (0, state()), (msiexec("/x", code), machine()))
print("        still in the folder:", [p.name for p in HOME.glob("*")])

# ----------------------------------------------------------------------------------------------------------------------
title("2. Who owns a file")


def component_state() -> str:
    path, size = ctypes.create_unicode_buffer(300), ctypes.c_uint32(300)
    number = msi.library.MsiGetComponentPathW(code, PROGRAM, path, ctypes.byref(size))
    return {3: "installed", 2: "absent", -1: "unknown", -7: "not used", 1: "advertised", 4: "from source"}.get(number, str(number))


clean()
msiexec("/i", p240)
(HOME / "help.txt").unlink()
check("a missing file that isn't the key path goes unnoticed", "installed", component_state())
(HOME / "larkspur.exe").unlink()
check("a missing key file is noticed", True, component_state() != "installed")
clean()
HOME.mkdir()
(HOME / "larkspur.exe").write_bytes(compile_program("9.9.9").read_bytes())
check("a newer key file keeps the whole component away", (0, state("2.4.0", "9.9.9", "2.4.0", "-", 0)), (msiexec("/i", p240), machine()))
quote(r"higher versioned keyfile|Disallowing installation", 2)
clean()
twin = package("3.0.0", name="Larkspur Tools", family=OTHER, program=compile_program("2.4.0"), numbers="2.4.0.0",
               codes=(msi.new_guid(), msi.new_guid()))
msiexec("/i", p240), msiexec("/i", twin)
print("        two products, two components, one file:", machine())
check("two components claim one file, one product leaves", (0, "3.0.0", "-"),
      (msiexec("/x", code), ", ".join(records().values()), larkspur.say_version()))
clean()
twin = package("3.0.0", name="Larkspur Tools", family=OTHER, program=compile_program("2.4.0"), numbers="2.4.0.0")
msiexec("/i", p240), msiexec("/i", twin)
check("the same with one component code: the file stays", (0, "3.0.0", "2.4.0"),
      (msiexec("/x", code), ", ".join(records().values()), larkspur.say_version()))

# ----------------------------------------------------------------------------------------------------------------------
title("3. Upgrades and identity")


def after(old, new):
    clean()
    first, second = msiexec("/i", old), msiexec("/i", new)
    return second if first == 0 else f"the first failed with {first}", machine()


both = "recorded 2.4.0, 2.4.1"
check("the same upgrade code: replaced", (0, whole("2.4.1")), after(p240, p241))
quote(r"FindRelatedProducts: Found|RemoveExistingProducts: Uninstall|Doing action: RemoveExistingProducts", 3)
happened = after(p240, package("2.4.1", family=OTHER, name="Larkspur Two"))
check("another upgrade code: both stay", (0, both), (happened[0], happened[1].split(" |")[0]))
print("       ", happened[1])
for text, old, new, expected, runs in (
        ("candidate and release both 2.5.0, and both files 2.5.0.0", package("2.5.0-rc.1"), package("2.5.0"), "2.5.0, 2.5.0", "2.5.0-rc.1"),
        ("the same, but both files say 0.0.0.0, in US English", package("2.5.0-rc.1", numbers="0.0.0.0", language="1033"),
         package("2.5.0", numbers="0.0.0.0", language="1033"), "2.5.0, 2.5.0", "2.5.0-rc.1"),
        ("the same, but the files say 2.5.0.193 and 2.5.0.240", package("2.5.0-rc.1", numbers="2.5.0.193"),
         package("2.5.0", numbers="2.5.0.240"), "2.5.0, 2.5.0", "2.5.0"),
        ("the difference in a fourth field", package("2.5.0.193"), package("2.5.0.240"), "2.5.0.193, 2.5.0.240", "2.5.0.240"),
        ("the difference in the third field", package("2.5.193"), package("2.5.240"), "2.5.240", "2.5.240")):
    happened = after(old, new)
    check(text, (0, f"recorded {expected} | runs {runs}"), (happened[0], happened[1].split(" | settings")[0]))
    print("       ", happened[1])
    quote(r"File: .*larkspur\.exe", 1)
    if "rc.1" in runs:
        look("  after removing the candidate", (msiexec("/x", product_code(old)), machine()))
        look("  after repairing the release", (msiexec("/f", product_code(new)), machine()))
        quote(r"File: .*larkspur\.exe", 1)
        look("  after repairing it with /fa", (msiexec("/fa", product_code(new)), machine()))
check("a downgrade that the package refuses", (1603, whole("2.4.1")), after(p241, p240))
quote(r"Product: .* -- ", 2)
happened = after(p241, package("2.4.0", refuse_newer=False))
check("a downgrade that nobody refuses", (0, both), (happened[0], happened[1].split(" |")[0]))
print("       ", happened[1])
look("rebuilt with the same product code and version", after(p240, package("2.4.0", product=product_code(p240))))
quote(r"MainEngineThread is returning", 1)
mine = package("2.4.0", per_user=True, folder="Larkspur for me")
for text, order in (("the user's first", (mine, p241)), ("the machine's first", (p241, mine))):
    happened = after(mine, p241)
    check("installed for one user, upgraded for the machine", (0, "recorded 2.4.0 for one user, 2.4.1"), (happened[0], happened[1].split(" |")[0]))
    quote(r"FindRelatedProducts: ", 1)
    codes = [msiexec("/x", product_code(file)) for file in order]
    look(f"  both removed, {text}", (codes, machine()))
    print("        left in the user's folder:", [f.name for f in Path(os.environ["LOCALAPPDATA"], "Larkspur for me").glob("*")])
for old, new in (("2025.12.1", "2026.12.1"), ("2047.1.1", "2048.1.1"), ("2.4.65535", "2.4.65536"), ("2.4.65536", "2.4.65537")):
    look(f"numbers that don't fit: {old}, then {new}",
         after(package(old, numbers="1.0.0.0", program=compile_program(old, "1.0.0.0")),
               package(new, numbers="2.0.0.0", program=compile_program(new, "2.0.0.0"))))
    for product in records():
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL + "\\" + product) as key:
            print("            DisplayVersion", winreg.QueryValueEx(key, "DisplayVersion")[0], "is kept as",
                  hex(winreg.QueryValueEx(key, "Version")[0]))

# ----------------------------------------------------------------------------------------------------------------------
title("4. Failing in the middle")
clean()
rules = [LAB / f"rule{n}.txt" for n in (1, 2, 3)]
actions = [("Look", IMMEDIATE, f'cmd.exe /c "if exist "{HOME}\\larkspur.exe" (echo program there>>{ACTIONS}) else (echo program not there yet>>{ACTIONS})"',
            4001, "NOT REMOVE"),
           ("RuleOne", IMMEDIATE, write_line("rule", rules[0]), 4002, "NOT REMOVE"),
           ("RuleTwo", DEFERRED, write_line("rule", rules[1]), 4003, "NOT REMOVE"),
           ("UndoThree", ROLLBACK, f'cmd.exe /c "del {rules[2]}"', 4004, "NOT REMOVE"),
           ("RuleThree", DEFERRED, write_line("rule", rules[2]), 4005, "NOT REMOVE"),
           ("Count", DEFERRED, f'cmd.exe /c "dir /b {LAB}\\rule*.txt>>{ACTIONS}"', 4006, "NOT REMOVE"), FAIL]
check("a first installation that fails at the end", (1603, state()), (msiexec("/i", package("2.4.0", actions=actions)), machine()))
check("the first pass comes before any file is there", "program not there yet", notes(ACTIONS).split(" / ")[0])
check("all three rules had been made", 3, notes(ACTIONS).count("rule"))
check("left behind: the immediate one, and the deferred one without an undo", ["rule1.txt", "rule2.txt"], [r.name for r in rules if r.exists()])
quote(r"^\(s\) (Executing op: ActionStart\(Name=(Rollback|Fail|UndoThree)|Note: 1: 1722|Running Script|Rollback|User policy)|^Rollback", 5)
clean()
POLICIES = r"SOFTWARE\Policies\Microsoft\Windows\Installer"


def policy(name, value):
    """Set one of Windows Installer's policies for the machine, or remove it with None."""
    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, POLICIES) as key:
        winreg.DeleteValue(key, name) if value is None else winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


look("the same with DISABLEROLLBACK=1 on the command line", (msiexec("/i", package("2.4.0", actions=[FAIL]), "DISABLEROLLBACK=1"), machine()))
print("        files:", sorted(p.name for p in HOME.glob("*")))
quote(r"RollbackDisabled|DISABLEROLLBACK", 3)
clean()
policy("DisableRollback", 1)
check("the same with the policy DisableRollback: what was done stays", (1603, "2.4.0"),
      (msiexec("/i", package("2.4.0", actions=[FAIL])), larkspur.say_version()))
print("       ", machine())
quote(r"RollbackDisabled|policy value 'DisableRollback'", 3)
policy("DisableRollback", None)

stubborn = package("2.4.0", actions=[("Refuse", DEFERRED, "cmd.exe /c exit 1", 6490, 'REMOVE="ALL" AND NOT LETGO')])
# What the customer has when the new version fails, and when removing the old version fails.
forecast = {1: (state(), None), 2: (whole("2.4.0"), None), 3: (whole("2.4.0"), whole("2.4.0")), 4: (whole("2.4.0"), both)}
for place, (new_fails, old_fails) in forecast.items():
    check(f"old version removed at place {place}, the new one fails", (1603, new_fails), after(p240, package("2.4.1", place=place, actions=[FAIL])))
    happened = after(stubborn, package("2.4.1", place=place))
    if old_fails is None:
        look(f"old version removed at place {place}, and that fails", happened)
    elif place == 4:
        check(f"old version removed at place {place}, and that fails", old_fails, happened[1].split(" |")[0])
        print("       ", happened)
    else:
        check(f"old version removed at place {place}, and that fails", (1603, old_fails), happened)

# ----------------------------------------------------------------------------------------------------------------------
title("5. Whose code removes the old version")
goodbye = lambda version: ("Goodbye", DEFERRED, write_line(f"removed by the code of {version}, UPGRADINGPRODUCTCODE is '[UPGRADINGPRODUCTCODE]'"),
                           3000, 'REMOVE="ALL"')
new = package("2.4.1", actions=[goodbye("2.4.1")])
after(package("2.4.0", actions=[goodbye("2.4.0")]), new)
check("the upgrade runs the code that came with 2.4.0", f"removed by the code of 2.4.0, UPGRADINGPRODUCTCODE is '{product_code(new)}'", notes(ACTIONS))
ACTIONS.unlink(missing_ok=True)
msiexec("/x", product_code(new))
check("a plain uninstall leaves that property empty", "removed by the code of 2.4.1, UPGRADINGPRODUCTCODE is ''", notes(ACTIONS))

shipped_code = msi.new_guid()                                     # 2.4.0 went out with an uninstaller that always fails
shipped = package("2.4.0", product=shipped_code, actions=[("Goodbye", DEFERRED, "cmd.exe /c exit 1", 3000, 'REMOVE="ALL" AND NOT LETGO')])
corrected = package("2.4.0", product=shipped_code, actions=[goodbye("the corrected 2.4.0")])
check("a faulty uninstaller stops the upgrade", (1603, whole("2.4.0")), after(shipped, p241))
in_the_copy = lambda: msi.read_value(kept_copy(shipped_code), "SELECT `Target` FROM `CustomAction` WHERE `Action` = 'Goodbye'").split(",")[0]
print("        in the copy that the engine keeps:", in_the_copy())
check("the corrected 2.4.0 is run over it with /fvomus", (0, whole("2.4.0")), (msiexec("/fvomus", corrected), machine()))
print("        in the copy that the engine keeps:", in_the_copy())
ACTIONS.unlink(missing_ok=True)
check("then the upgrade goes through", (0, whole("2.4.1")), (msiexec("/i", p241), machine()))
check("and it ran the corrected code", True, notes(ACTIONS).startswith("removed by the code of the corrected 2.4.0"))
for text, file, how in (("the same file under another name", corrected.with_name("larkspur-2.4.0-fixed.msi"), ["/fvomus"]),
                        ("the other documented command, same name", corrected, ["REINSTALL=ALL", "REINSTALLMODE=vomus", "/i"])):
    clean()
    msiexec("/i", shipped)
    if not file.exists():
        file.write_bytes(corrected.read_bytes())
    look(text, (msiexec(*how, file), "corrected" in in_the_copy()))
    quote(r"^Error \d+|MainEngineThread is returning", 2)

# ----------------------------------------------------------------------------------------------------------------------
title("6. Settings that the customer changed, and an upgrade")


def upgrade_changed(old, new, safely=False):
    clean()
    msiexec("/i", old)
    edit_settings(safely)
    return msiexec("/i", new), machine().split(" | ")[2]


check("old version removed first: the changes are gone", (0, "settings 2.4.1"), upgrade_changed(p240, p241))
over241 = package("2.4.1", place=3)
check("new version installed over it: the changes stay", (0, "settings the customer's"), upgrade_changed(p240, over241))
quote(r"File: .*settings\.ini", 1)
look("the same, but the program saved them by writing a new file and renaming it", upgrade_changed(p240, over241, safely=True))
quote(r"File: .*settings\.ini", 1)
for text, flags, expected in (("permanent (16)", 16, "the customer's"), ("never overwrite (128)", 128, None), ("both (144)", 144, None)):
    keep = (PROGRAM, msi.new_guid())
    old, new = [package(v, settings_flags=flags, codes=keep) for v in ("2.4.0", "2.4.1")]
    happened = upgrade_changed(old, new)
    if expected:
        check(f"old version removed first, component marked {text}: they stay", (0, f"settings {expected}"), happened)
    else:
        look(f"old version removed first, component marked {text}", happened)
    quote(r"File: .*settings\.ini|FileRemove\(.*settings|Component: Settings;", 5)
    look("  and after the last uninstall", (msiexec("/x", product_code(new)), machine()))
for text, language in (("made by the C# compiler", "0"), ("with a record in US English", "1033")):
    old, new = [dict(version=v, program=compile_program(v, "0.0.0.0", language), numbers="0.0.0.0", language=language) for v in ("2.4.0", "2.4.1")]
    happened = after(package(**old), package(**new, place=3))
    check(f"both programs say 0.0.0.0 inside ({text}), new installed over old: the old one stays", (0, "recorded 2.4.1 | runs 2.4.0"),
          (happened[0], happened[1].split(" | settings")[0]))
    quote(r"File: .*larkspur\.exe", 1)

# ----------------------------------------------------------------------------------------------------------------------
title("7. Two at once, and an engine that dies")
other = package("1.0.0", name="Otherthing", family=msi.new_guid(), codes=(msi.new_guid(), msi.new_guid()), folder="Otherthing")
sleep = lambda seconds, where: ("Sleep", DEFERRED, f'cmd.exe /c "if exist {LAB}\\sleepy (echo.>{LAB}\\asleep&ping -n {seconds} 127.0.0.1>nul)"',
                                where, "NOT REMOVE")                # sleeps only while a file named sleepy exists


def start_and_wait(package_file):
    (LAB / "sleepy").touch()
    client = msiexec("/i", package_file, wait=False)
    log, limit = larkspur.latest_log, time.monotonic() + 60
    while not (LAB / "asleep").exists() and time.monotonic() < limit:
        time.sleep(0.2)
    (LAB / "sleepy").unlink()
    return client, log


def leftovers() -> str:
    found = []
    for name in ("InProgress", r"Rollback\Scripts"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Installer" + "\\" + name) as key:
                found.append(f"{name}: {winreg.QueryInfoKey(key)[1]} value(s)")
        except OSError:
            found.append(f"{name}: none")
    saved = Path(r"C:\Config.Msi")
    return "; ".join(found) + "; C:\\Config.Msi: " + (", ".join(sorted({p.suffix for p in saved.glob("*")})) or "empty" if saved.exists() else "gone")


clean()
client, _ = start_and_wait(package("2.4.0", actions=[sleep(9, 6480)]))
began = time.monotonic()
check("a second installation while one is running", 1618, msiexec("/i", other))
print(f"        it answered after {time.monotonic() - began:.1f} s; the first one ended with {client.wait()}")

slow = package("2.4.1", actions=[sleep(90, 3900)])                 # after the old version is gone, before the new files are there
for what_next, following in (("another product is installed next", other), ("the same file is started again", slow),
                             ("the next version is started", package("2.4.2"))):
    clean()
    msiexec("/i", p240)
    client, log = start_and_wait(slow)
    subprocess.run(["taskkill", "/F", "/IM", "msiexec.exe"], capture_output=True)
    subprocess.run(["taskkill", "/F", "/IM", "PING.EXE"], capture_output=True)
    client.wait()
    look("the engine killed halfway through an upgrade from 2.4.0 to 2.4.1", machine())
    print("        what it left:", leftovers())
    if following is other:
        subprocess.run(["net", "start", "msiserver"], capture_output=True)
        time.sleep(5)
        look("  after starting the engine's service again", machine())
    look("  " + what_next, (msiexec("/i", following), machine()))
    quote(r"Server Locked|Error 170\d", 3)
    print("        what is left:", leftovers())
    msiexec("/x", product_code(other))

# ----------------------------------------------------------------------------------------------------------------------
title("8. An upgrade while the program is running")
in_use = r"RESTART MANAGER|held in use|Info 1903|[Rr]eboot|restart"


def waiting() -> list:
    """Files that Windows will delete or replace when it starts the next time."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager") as key:
        try:
            names = winreg.QueryValueEx(key, "PendingFileRenameOperations")[0]
        except OSError:
            return []
    return [f"{old} -> {new or 'deleted'}".replace("*1", "").replace("\\??\\", "").replace("!", "") for old, new in zip(names[::2], names[1::2])
            if "rbf" in old.lower() or "arkspur" in old + new or "Config.Msi" in old]


def upgrade_running(mode, *more, new=p241, how="/i"):
    clean()
    before = waiting()
    msiexec("/i", p240)
    running = subprocess.Popen([HOME / "larkspur.exe", mode], creationflags=subprocess.DETACHED_PROCESS)
    time.sleep(3)
    result = msiexec(how, new, *more), machine()
    time.sleep(3)
    alive = running.poll() is None
    if alive:
        running.kill()
    print(f"        the program that was running (process {running.pid}) is", "still running" if alive else f"gone, exit code {running.returncode}")
    print("        its diary:", notes(DIARY))
    print("        left for the next start of Windows:", [w for w in waiting() if w not in before] or "nothing")
    return result, alive, running.pid


result, alive, pid = upgrade_running("window")
check("a silent upgrade closes the program without asking", ((0, whole("2.4.1")), False), (result, alive))
quote(in_use, 8)
look("  lines of the log with the number of the process", len([line for line in larkspur.latest_log.read_text(encoding="utf-16", errors="replace").splitlines() if re.search(rf"\b{pid}\b", line)]))
result, alive, pid = upgrade_running("register")
check("a program that registered is started again, in its new version", True, "larkspur 2.4.1 started (restarted)" in notes(DIARY))
print("       ", result)
subprocess.run(["taskkill", "/F", "/IM", "larkspur.exe"], capture_output=True)
for text, mode, new, how in (("a program that refuses to close", "refuse", p241, "/i"),
                             ("the same, but the new version is installed over the old one", "refuse", over241, "/i"),
                             ("a program that refuses to close, and an uninstall", "refuse", p240, "/x"),
                             ("a program that also holds a data file open", "hold", p241, "/i"),
                             ("the same, installed over the old one", "hold", over241, "/i")):
    result, alive, pid = upgrade_running(mode, new=new, how=how)
    look(text, (result, "still running" if alive else "gone"))
    quote(r"Successfully shut down all applications that|[Ff]ailed to shut|Info 1603|Info 1903|Error 1[0-9]{3}|[Rr]eboot required|system restart", 7)
result, alive, pid = upgrade_running("window", "MSIRESTARTMANAGERCONTROL=Disable")
check("Restart Manager switched off on the command line: a restart is asked for", (3010, True), (result[0], alive))
quote(in_use, 5)
policy("DisableAutomaticApplicationShutdown", 1)
result, alive, pid = upgrade_running("window")
check("Restart Manager switched off by policy: a restart is asked for", (3010, True), (result[0], alive))
policy("DisableAutomaticApplicationShutdown", None)
print("       ", result[1])
quote(in_use, 10)
clean()

print(f"\n{len(surprises)} surprises" + "".join(f"\n  - {s}" for s in surprises))
