"""Install, upgrade, break and remove a made-up product with real NSIS installers.

    python try_nsis.py                 needs an administrator, on a machine that you are going to throw away

Every line that begins with "as expected" or "SURPRISE" was compared with an answer written down before the first run.
"""
import os, platform, subprocess, sys, time
from pathlib import Path
from answers import check, look, surprises, title
from larkspur import DIARY, HOME, LAB, build, clean, compile_only, files_there, machine, records, says, version_record
from nsis import COMPILER, setup, silently
from processes import Locked, Running, press, run

LAB.mkdir(exist_ok=True)
print(platform.platform(), "| NSIS", subprocess.run([COMPILER, "/VERSION"], capture_output=True, text=True).stdout.strip())

NEW = "2.4.1: engine.dll help.txt larkspur.exe settings.ini theme.txt"
WHOLE = {"2.4.0": "2.4.0: engine.dll help.txt larkspur.exe legacy.txt settings.ini | record 2.4.0 | larkspur 2.4.0 with engine 2.4.0 | shortcut yes, value yes",
         "upgraded": f"2.4.0: legacy.txt; {NEW} | record 2.4.1 | larkspur 2.4.1 with engine 2.4.1 | shortcut yes, value yes",
         "nothing": "no files | record none | no program | shortcut no, value no"}


def install(installer, more="", limit=60):
    return run(silently(installer, more), limit)


def uninstall(more=""):
    return run(f'"{HOME / "uninstall.exe"}" /S {more}'.strip())


p240, p241 = setup("2.4.0"), setup("2.4.1")
print(f"\nThe script of 2.4.1:\n\n{(p241.parent / 'larkspur.nsi').read_text(encoding='utf-8-sig')}")


def fresh():
    clean()
    code = install(p240)
    assert code == 0, code


# ----------------------------------------------------------------------------------------------------------------------------
title("1. Silent installation and the number at the end")
clean()
check("a first installation", (0, WHOLE["2.4.0"]), (install(p240), machine()))
look("in the list of installed programs", records())
check("an upgrade", (0, WHOLE["upgraded"]), (install(p241), machine()))
clean()
code = run(f'"{p240}" /s', 15)
check("a small /s isn't silent", True, str(code).startswith("no end"))
look("  what happened", code)

fresh()
with Locked(HOME / "help.txt"):
    check("a file that can't be written: skipped, and success", 0, install(p241))
    look("  it took", f"{run.seconds:.1f} s")
look("  afterwards", machine())
strict = setup("2.4.1", head="AllowSkipFiles off")
fresh()
with Locked(HOME / "help.txt"):
    check("the same with AllowSkipFiles off", 2, install(strict))
look("  afterwards", machine())
trying = setup("2.4.1", head="SetOverwrite try")
fresh()
with Locked(HOME / "help.txt"):
    check("the same with SetOverwrite try", 0, install(trying))
watched = setup("2.4.1", before="  ClearErrors", after="  IfErrors 0 +2\n  SetErrorLevel 5")
fresh()
with Locked(HOME / "help.txt"):
    code = install(watched)
look("ClearErrors before and IfErrors after all the files", (code, machine()))

for text, options, expected, state in (
        (".onInit says Abort", {"more": "Function .onInit\n  Abort\nFunctionEnd"}, 2, "2.4.0"),
        (".onInit says Quit", {"more": "Function .onInit\n  Quit\nFunctionEnd"}, 2, "2.4.0"),
        (".onInit says SetErrorLevel 7 and Quit", {"more": "Function .onInit\n  SetErrorLevel 7\n  Quit\nFunctionEnd"}, 7, "2.4.0"),
        ("the section says Abort before its files", {"before": "  Abort"}, 2, "2.4.0"),
        ("a program that it starts fails, and nobody looks", {"after": "  ExecWait 'cmd.exe /c exit 7'"}, 0, "upgraded"),
        ("a program that it starts doesn't exist, and nobody looks", {"after": "  ExecWait '$INSTDIR\\nobody.exe'"}, 0, "upgraded"),
        ("it asks for a restart (SetRebootFlag true)", {"after": "  SetRebootFlag true"}, 0, "upgraded"),
        ("the same, with IfRebootFlag and SetErrorLevel 3010", {"after": "  SetRebootFlag true\n  IfRebootFlag 0 +2\n  SetErrorLevel 3010"}, 3010, "upgraded")):
    fresh()
    package = setup("2.4.1", **options)
    check(text, (expected, WHOLE[state]), (install(package), machine()))


def by_hand(installer) -> object:
    """A person presses Cancel on the first page."""
    running, end = Running(f'"{installer}"'), time.time() + 30
    while running.wait(0.3) is None and time.time() < end:
        for window, kind, caption, inside in running.windows():
            if any("Cancel" in text for _, text in inside):
                print("            on the screen:", caption, "|", " / ".join(text for _, text in inside))
                press(window, 2)                               # "Cancel"
    code = running.wait(1)
    if code is None:
        running.kill_all()
    return "no end" if code is None else code


fresh()
check("a person cancels before the work begins", (1, WHOLE["2.4.0"]), (by_hand(setup("2.4.1", head="Page directory")), machine()))

fresh()
running = Running(f'"{HOME / "uninstall.exe"}" /S')
code, seconds, state = running.wait(60), running.seconds(), machine()
running.wait_for_all(60)
check("the uninstaller comes back before it has done its work", (0, False), (code, state == WHOLE["nothing"]))
look("  it came back", f"after {seconds:.2f} s, with: {state}")
look("  the copy that did the work ended", f"after {running.seconds():.2f} s, with: {machine()}")
fresh()
code = uninstall(f"_?={HOME}")
look("with _?= it waits", (code, f"{run.seconds:.2f} s", machine(), files_there()))
refuses = setup("2.4.0", more="Function un.onInit\n  SetErrorLevel 7\n  Abort\nFunctionEnd")
clean()
install(refuses)
check("the uninstaller fails with 7: what a script gets", 0, uninstall())
check("  and with _?=", 7, uninstall(f"_?={HOME}"))

# ----------------------------------------------------------------------------------------------------------------------------
title("2c. It fails by itself")
clean()
broken = setup("2.4.0", after="  Abort")
look("a first installation fails at its last step (exit code, machine)", (install(broken), machine()))
broken = setup("2.4.1", before="  SetOutPath \"$INSTDIR\"\n" + "\n".join(f'  File "/oname={n}" "{p}"' for n, p in list(build("2.4.1").items())[:1]) + "\n  Abort")
fresh()
code = install(broken)
check("an upgrade fails after its first file: nothing is undone", (2, "larkspur 2.4.1 doesn't start: MissingMethodException", "2.4.0"), (code, says(), records()[0][2]))
look("  afterwards", machine())
check("the same installer without the fault repairs it", (0, WHOLE["upgraded"]), (install(p241), machine()))

# ----------------------------------------------------------------------------------------------------------------------------
title("3. Finding the old version")
elsewhere = Path(r"C:\Tools\Larkspur")
clean()
install(p240, f"/D={elsewhere}")
check("another folder, and InstallDirRegKey: the upgrade goes there", (0, "larkspur 2.4.1 with engine 2.4.1", "no program"),
      (install(p241), says(elsewhere / "larkspur.exe"), says()))
run(f'"{elsewhere / "uninstall.exe"}" /S _?={elsewhere}')
subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", str(elsewhere)])
fresh()
check("files that the new version no longer has stay", "2.4.0", (install(p241), files_there().get("legacy.txt"))[1])
uninstall()
time.sleep(3)
check("and stay after the uninstaller, which doesn't know them", ["legacy.txt"], list(files_there()))
first = setup("2.4.1", before='  ReadRegStr $0 HKLM "Software\\Larkspur" "InstallDir"\n  StrCmp $0 "" +2\n  ExecWait \'"$0\\uninstall.exe" /S _?=$0\'')
fresh()
look("the old uninstaller runs first, with _?=", (install(first), machine()))

# ----------------------------------------------------------------------------------------------------------------------------
title("4. The version number inside a file")
CASES = [("higher", "2.4.0.0", "2.4.1.0"), ("equal", "2.5.0.0", "2.5.0.0"), ("lower", "2.4.1.0", "2.4.0.0"), ("zeros", "0.0.0.0", "0.0.0.0"),
         ("new_has_none", "2.4.0.0", None), ("old_has_none", None, "2.4.1.0"), ("neither", None, None), ("fourth", "2.4.0.7", "2.4.0.8")]
first = {f"{name}.dll": compile_only(f"{name}.dll", old, "first") for name, old, _ in CASES}
second = {f"{name}.dll": compile_only(f"{name}.dll", new, "second") for name, _, new in CASES}
clean()
install(setup("2.4.0", first))
check("all of them are replaced", (0, {"second"}), (install(setup("2.4.1", second)), {v for v in files_there().values() if v != "uninstaller"}))
for path in second.values():
    os.utime(path, (1_600_000_000, 1_600_000_000))             # the new files have older dates than the old ones
clean()
install(setup("2.4.0", first))
check("SetOverwrite ifnewer, and the new files have older dates: none is replaced", (0, {"first"}),
      (install(setup("2.4.1", second, head="SetOverwrite ifnewer")), {v for v in files_there().values() if v != "uninstaller"}))
clean()
install(p241)
check("2.4.0 over 2.4.1: not refused, everything goes back", (0, "larkspur 2.4.0 with engine 2.4.0", "2.4.0"), (install(p240), says(), records()[0][2]))
look("  afterwards", machine())

look("what Windows says about the installer itself", version_record(p241))
look("  read with exe_version.py", subprocess.run([sys.executable, "exe_version.py", p241], capture_output=True, text=True).stderr.strip().split("\n")[-1])

# ----------------------------------------------------------------------------------------------------------------------------
title("5. The program is running")


def while_running(mode, package):
    fresh()
    running = Running(f'"{HOME / "larkspur.exe"}" {mode}')
    time.sleep(3)
    code, still = install(package), running.process.poll() is None
    line = machine()
    subprocess.run(["taskkill", "/f", "/im", "larkspur.exe"], capture_output=True)
    print(f"            the old program {'is still running' if still else 'has ended'}; its diary: {DIARY.read_text().splitlines()}")
    return code, line, still


code, line, still = while_running("window", p241)
check("nobody closes it, and the installer reports success", (0, True), (code, still))
look("  afterwards", line)
code, line, still = while_running("window", strict)
check("with AllowSkipFiles off: 2, and nothing changed because the program is the first file", (2, True, WHOLE["2.4.0"]), (code, still, line))

# ----------------------------------------------------------------------------------------------------------------------------
title("6. For one user, and what is left")
own = Path(os.environ["LOCALAPPDATA"], r"Programs\Larkspur")
clean()
mine = setup("2.4.0", level="user", root="HKCU", folder=r"$LOCALAPPDATA\Programs")
check("RequestExecutionLevel user, HKCU and a folder of the user", (0, "larkspur 2.4.0 with engine 2.4.0", ["user"]),
      (install(mine), says(own / "larkspur.exe"), [where for where, *_ in records()]))
check("then the same product for the machine: both", (0, 2), (install(p241), len(records())))
look("  in the list", records())
fresh()
(HOME / "settings.ini").write_text("theme=dark ; the customer's\n")
(HOME / "larkspur.log").write_text("written by the program\n")
uninstall()
time.sleep(3)
check("the uninstaller leaves what its script doesn't name, and takes changed settings", ["larkspur.log"], list(files_there()))

print(f"\n{len(surprises)} surprises" + "".join(f"\n  {text}" for text in surprises))
