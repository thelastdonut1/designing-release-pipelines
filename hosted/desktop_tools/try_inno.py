"""Install, upgrade, break, kill and remove a made-up product with real Inno Setup installers.

    python try_inno.py                 needs an administrator, on a machine that you are going to throw away

Every line that begins with "as expected" or "SURPRISE" was compared with an answer written down before the first run.
"""
import os, platform, re, shutil, subprocess, sys, time, winreg
from pathlib import Path
from answers import check, look, surprises, title
from inno import APP_ID, SILENT, compiler_version, log_of, setup, silently
from larkspur import DIARY, HOME, LAB, build, clean, compile_only, files_there, machine, records, says, shortcuts, version_record
from processes import Locked, Running, close, press, run

LAB.mkdir(exist_ok=True)
print(platform.platform(), "|", compiler_version())
look("iscc on the PATH", shutil.which("iscc"))

NEW = "2.4.1: engine.dll help.txt larkspur.exe settings.ini theme.txt"
WHOLE = {"2.4.0": "2.4.0: engine.dll help.txt larkspur.exe legacy.txt settings.ini | record 2.4.0 | larkspur 2.4.0 with engine 2.4.0 | shortcut yes, value yes",
         "2.4.1": f"{NEW} | record 2.4.1 | larkspur 2.4.1 with engine 2.4.1 | shortcut yes, value yes",
         "upgraded": f"2.4.0: legacy.txt; {NEW} | record 2.4.1 | larkspur 2.4.1 with engine 2.4.1 | shortcut yes, value yes",
         "nothing": "no files | record none | no program | shortcut no, value no"}


def install(installer, more="", limit=120):
    return run(silently(installer, more), limit)


def uninstall(folder=None, number="000"):
    program = (folder or HOME) / f"unins{number}.exe"
    code = run(f'"{program}" {SILENT}') if program.exists() else "no uninstaller"
    time.sleep(1.5)                                            # it deletes itself after it has reported back
    return code


def quote(installer, pattern, most=6):
    """Lines of the installer's log that match, without the time in front of them."""
    lines = [line[26:].strip() for line in log_of(installer).splitlines() if re.search(pattern, line)]
    for line in lines[:most]:
        print("            log:", line)


def fresh(version="2.4.0"):
    clean()
    code = install({"2.4.0": p240, "2.4.1": p241}[version])
    assert code == 0, code


p240, p241 = setup("2.4.0"), setup("2.4.1")
print(f"\nThe script of 2.4.1:\n\n{(p241.parent / 'larkspur.iss').read_text(encoding='utf-8-sig')}")

# ----------------------------------------------------------------------------------------------------------------------------
title("1. Silent installation and the number at the end")
clean()
check("a first installation", (0, WHOLE["2.4.0"]), (install(p240), machine()))
look("in the list of installed programs", records())
look("in the folder", files_there())
check("an upgrade", (0, WHOLE["upgraded"]), (install(p241), machine()))
look("in the list of installed programs", records())

fresh()
with Locked(HOME / "help.txt"):
    code = install(p241)
check("a file that can't be written", 5, code)
look("  it took", f"{run.seconds:.1f} s; afterwards {machine()}")
quote(p241, r"Retrying|Defaulting|canceled|Rolling|Deleting|exit code|Message box|Failed", 14)
fresh()
with Locked(HOME / "help.txt"):
    code = run(silently(p241, silent="/VERYSILENT /NORESTART"), 25)
check("the same without /SUPPRESSMSGBOXES", True, str(code).startswith("no end"))
look("  what happened", code)

for text, more, directives, expected in (
        ("the script says no at the start (InitializeSetup)", "[Code]\nfunction InitializeSetup: Boolean; begin Result := False; end;", {}, 1),
        ("the script finds a reason not to go on (PrepareToInstall)",
         "[Code]\nfunction PrepareToInstall(var NeedsRestart: Boolean): String; begin Result := 'not enough coffee'; end;", {}, 7),
        ("the same, and only a restart will help",
         "[Code]\nfunction PrepareToInstall(var NeedsRestart: Boolean): String; begin NeedsRestart := True; Result := 'restart first'; end;", {}, 8),
        ("the script makes a mistake at the start", "[Code]\nfunction InitializeSetup: Boolean; begin RaiseException('oops'); end;", {}, 1),
        ("wrong version of Windows", "", {"OnlyBelowVersion": "6.2"}, 1)):
    fresh()
    package = setup("2.4.1", more=more, directives=directives)
    check(text, (expected, WHOLE["2.4.0"]), (install(package), machine()))
    quote(package, r"Message box|returned False|raised|PrepareToInstall|Need to restart|not enough|restart first", 4)

for text, line, expected in (("a program that the installer starts fails", 'Filename: "{cmd}"; Parameters: "/c exit 7"; Flags: runhidden', 0),
                             ("a program that the installer should start doesn't exist", 'Filename: "{app}\\nobody.exe"', 0)):
    clean()
    package = setup("2.4.0", more="[Run]\n" + line)
    check(text, (expected, WHOLE["2.4.0"]), (install(package), machine()))
    quote(package, r"Process exit code|Exception message|Message box|CreateProcess", 4)


def by_hand(installer, arguments, when) -> object:
    """A person closes the installer's window once, and says yes. when() says that the moment has come."""
    running, end, closed = Running(f'"{installer}" {arguments}'), time.time() + 60, False
    while running.wait(0.2) is None and time.time() < end:
        for window, kind, caption, inside in running.windows():
            if "Exit Setup" in caption:
                print("            on the screen:", caption, "|", " / ".join(" ".join(text.split()) for _, text in inside))
                press(window, 6)                               # "Yes"
            elif kind == "TWizardForm" and not closed and when():
                close(window)
                closed = True
        time.sleep(0.3)
    code = running.wait(5)
    if code is None:
        running.kill_all()
    return "no end" if code is None else code


fresh()
check("a person cancels before the work begins", (2, WHOLE["2.4.0"]), (by_hand(p241, "/SP-", lambda: True), machine()))
fresh()
PAUSE = "[Code]\nprocedure Pause; var N: Integer; begin for N := 1 to 100 do begin Sleep(50); WizardForm.Update; end; end;"
wait = setup("2.4.1", more=f"[Files]\nSource: \"{build('2.4.1')['help.txt']}\"; DestDir: \"{{app}}\"; DestName: \"late.txt\"; BeforeInstall: Pause\n{PAUSE}")
code = by_hand(wait, "/SILENT /NORESTART", lambda: (HOME / "theme.txt").exists())
check("a person cancels while files are being copied", 5, code)
look("  afterwards", machine())

title("1f. A restart is needed")
PENDING = r"SYSTEM\CurrentControlSet\Control\Session Manager"


def pending(forget=False) -> list:
    """What Windows will do to our files at the next restart."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PENDING, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
        try:
            names = winreg.QueryValueEx(key, "PendingFileRenameOperations")[0]
        except OSError:
            return []
        ours = [(old.replace("\\??\\", ""), new.replace("\\??\\", "").lstrip("!")) for old, new in zip(names[::2], names[1::2]) if "Larkspur" in old]
        if forget:
            rest = [n for pair in zip(names[::2], names[1::2]) if "Larkspur" not in pair[0] for n in pair]
            winreg.SetValueEx(key, "PendingFileRenameOperations", 0, winreg.REG_MULTI_SZ, rest)
        return ours


later = setup("2.4.1", flags_of={"help.txt": "restartreplace"})
fresh()
with Locked(HOME / "help.txt"):
    code = install(later)
check("a locked file with the flag restartreplace", 0, code)
look("  afterwards", machine())
look("  at the next restart", [f"{Path(a).name} -> {Path(b).name if b else '(deleted)'}" for a, b in pending()])
check("the same installer again, before the restart", 8, install(later))
quote(later, r"essage box|restart|completed", 6)
check("an installer of the next version, before the restart", 8, install(setup("2.4.2", flags_of={"help.txt": "restartreplace"})))
check("the next version without that flag, before the restart", 8, install(setup("2.4.2")))
pending(forget=True)
fresh()
with Locked(HOME / "help.txt"):
    check("with /RESTARTEXITCODE=3010", 3010, install(later, "/RESTARTEXITCODE=3010"))
pending(forget=True)

# ----------------------------------------------------------------------------------------------------------------------------
title("2c. It fails by itself")
OLD, FILES = build("2.4.0"), build("2.4.1")


def blocked(name="blocked.txt"):
    """Somebody has made a folder with the name of a file that the installer wants to write."""
    (HOME / name).mkdir(parents=True, exist_ok=True)


at_the_end = setup("2.4.0", {**OLD, "blocked.txt": OLD["help.txt"]})
clean()
blocked()
check("a first installation fails at its last file: everything is taken back", (5, WHOLE["nothing"]), (install(at_the_end), machine()))
quote(at_the_end, r"xception|Rolling|exit code|MoveFile|Defaulting", 6)
after_the_program = setup("2.4.1", {"larkspur.exe": FILES["larkspur.exe"], "blocked.txt": FILES["help.txt"], **FILES})
fresh()
blocked()
BROKEN = "larkspur 2.4.1 doesn't start: MissingMethodException"
check("an upgrade fails after its first file: the program doesn't start", (5, BROKEN, "2.4.0"), (install(after_the_program), says(), records()[0][2]))
look("  afterwards", machine())
check("the old installer again, to go back: success, and still broken", (0, BROKEN, "2.4.0"), (install(p240), says(), records()[0][2]))
check("the same, but its files have the flag ignoreversion: 2.4.0 is back", (0, WHOLE["2.4.0"]),
      (install(setup("2.4.0", flags="ignoreversion")), machine()))
fresh()
blocked()
install(after_the_program)
check("the new installer without the fault repairs it", (0, WHOLE["upgraded"]), (install(p241), machine()))
late = setup("2.4.1", registry='Root: HKLM; Subkey: "SECURITY\\Larkspur"; ValueType: string; ValueName: "x"; ValueData: "nobody may write here"')
fresh()
check("an upgrade fails after the shortcut and the registry value were written", 5, install(late))
check("  the old version has lost both", ([], "no"), (shortcuts(), machine().rsplit("value ")[-1]))
look("  afterwards", machine())
quote(late, r"Rolling|Deleting|RegCreateKeyEx", 9)
for text, words in (("raises an error", "RaiseException('oops')"), ("says Abort", "Abort")):
    fresh()
    package = setup("2.4.1", more=f"[Files]\nSource: \"{FILES['help.txt']}\"; DestDir: \"{{app}}\"; DestName: \"last.txt\"; AfterInstall: Mistake\n"
                    f"[Code]\nprocedure Mistake; begin {words}; end;")
    look(f"a function of the script (AfterInstall) {text}", (install(package), records()[0][2], says()))
    quote(package, r"oops|xception|Abort", 4)

# ----------------------------------------------------------------------------------------------------------------------------
title("3. Finding the old version")
fresh()
other = setup("2.4.1", directives={"AppId": "Larkspur-other"})
check("another AppId, the same folder: two records", (0, 2), (install(other), len(records())))
look("  uninstallers in the folder", [n for n in files_there() if n.startswith("unins")])
check("remove the old one: the new one breaks", False, (uninstall(), says())[1].startswith("larkspur 2.4.1 with"))
look("  afterwards", machine())
clean()
elsewhere = Path(r"C:\Tools\Larkspur")
install(p240, f'/DIR="{elsewhere}"')
check("the customer chose another folder: the upgrade goes there", (0, "larkspur 2.4.1 with engine 2.4.1", "no program"),
      (install(p241), says(elsewhere / "larkspur.exe"), says()))
uninstall(elsewhere)
fresh()
check("files that the new version no longer has stay", "2.4.0", (install(p241), files_there().get("legacy.txt"))[1])
check("and the uninstaller takes them away in the end", (0, WHOLE["nothing"]), (uninstall(), machine()))
named = setup("2.4.1", more='[InstallDelete]\nType: files; Name: "{app}\\legacy.txt"')
fresh()
check("[InstallDelete] names them: gone", (0, WHOLE["2.4.1"]), (install(named), machine()))

# ----------------------------------------------------------------------------------------------------------------------------
title("4. The version number inside a file")
CASES = [("higher", "2.4.0.0", "2.4.1.0"), ("equal", "2.5.0.0", "2.5.0.0"), ("lower", "2.4.1.0", "2.4.0.0"), ("zeros", "0.0.0.0", "0.0.0.0"),
         ("new_has_none", "2.4.0.0", None), ("old_has_none", None, "2.4.1.0"), ("neither", None, None), ("fourth", "2.4.0.7", "2.4.0.8")]
REPLACED = {"default": {"higher", "old_has_none", "neither", "fourth"}, "ignoreversion": {c[0] for c in CASES},
            "replacesameversion": {"higher", "old_has_none", "neither", "fourth", "equal", "zeros"}}
first = {f"{name}.dll": compile_only(f"{name}.dll", old, "first") for name, old, _ in CASES}
second = {f"{name}.dll": compile_only(f"{name}.dll", new, "second") for name, _, new in CASES}
print(f"            {'case':14}{'inside the old':16}{'inside the new':16}" + "".join(f"{flags:20}" for flags in REPLACED))
table = {}
for flags, expected in REPLACED.items():
    clean()
    install(setup("2.4.0", first, icons=False))
    package = setup("2.4.1", second, icons=False, flags=flags.replace("default", ""))
    code, there = install(package), files_there()
    table[flags] = {name: there.get(f"{name}.dll") for name, *_ in CASES}
    check(f"{flags}: replaced", (0, sorted(expected)), (code, sorted(n for n, v in table[flags].items() if v == "second")))
    if flags == "default":
        quote(package, r"Skipping", 8)
for name, old, new in CASES:
    print(f"            {name:14}{old or 'none':16}{new or 'none':16}" + "".join(f"{'replaced' if table[f][name] == 'second' else 'stays':20}" for f in REPLACED))

zeros = {"2.4.0": build("2.4.0", numbers="0.0.0.0"), "2.4.1": build("2.4.1", numbers="0.0.0.0")}
clean()
install(setup("2.4.0", zeros["2.4.0"]))
check("a program that always says 0.0.0.0 is never replaced", (0, "larkspur 2.4.0 with engine 2.4.0", "2.4.1"),
      (install(setup("2.4.1", zeros["2.4.1"])), says(), records()[0][2]))
none = {"2.4.0": build("2.4.0", numbers=None), "2.4.1": build("2.4.1", numbers=None)}
clean()
install(setup("2.4.0", none["2.4.0"]))
check("a program without a version record is", (0, "larkspur 2.4.1 with engine 2.4.1"), (install(setup("2.4.1", none["2.4.1"])), says()))
fresh("2.4.1")
check("2.4.0 over 2.4.1: not refused, and a mixture", (0, "larkspur 2.4.1 with engine 2.4.1", "2.4.0"), (install(p240), says(), records()[0][2]))
look("  afterwards", machine())
fresh("2.4.1")
back = setup("2.4.0", flags="ignoreversion")
check("the same with ignoreversion: everything goes back", (0, "larkspur 2.4.0 with engine 2.4.0", "2.4.0"), (install(back), says(), records()[0][2]))

look("what Windows says about the installer itself", version_record(p241))
look("  with VersionInfoVersion=2.4.1", version_record(setup("2.4.1", directives={"VersionInfoVersion": "2.4.1"})))

# ----------------------------------------------------------------------------------------------------------------------------
title("5. The program is running")


def diary() -> list:
    return DIARY.read_text().splitlines() if DIARY.exists() else []


def while_running(mode, package, more="", limit=60):
    fresh()
    running = Running(f'"{HOME / "larkspur.exe"}" {mode}')
    time.sleep(3)
    code = install(package, more, limit)
    seconds = run.seconds
    time.sleep(3)
    still = running.process.poll() is None
    line = machine()
    print(f"            it took {seconds:.1f} s; the old program {'is still running' if still else 'has ended'}; its diary: {diary()}")
    subprocess.run(["taskkill", "/f", "/im", "larkspur.exe"], capture_output=True)
    return code, line, still


code, line, still = while_running("window", p241)
check("closes when it's told to", (0, WHOLE["upgraded"], False), (code, line, still))
code, line, still = while_running("again", p241)
check("has registered to be started again", (0, WHOLE["upgraded"], True), (code, line, any("2.4.1 started" in entry for entry in diary())))
code, line, still = while_running("refuse", p241)
check("refuses to close", (5, True), (code, still))
look("  afterwards", line)
quote(p241, r"RestartManager|shut ?down|Retrying|Defaulting|Rolling|could not|Some applications", 10)
code, line, still = while_running("refuse", p241, "/FORCECLOSEAPPLICATIONS")
look("the same with /FORCECLOSEAPPLICATIONS", (code, line, "still running" if still else "ended"))
code, line, still = while_running("window", p241, "/NOCLOSEAPPLICATIONS")
check("with /NOCLOSEAPPLICATIONS", (5, True), (code, still))
mutex = setup("2.4.1", directives={"AppMutex": "Larkspur is running"})
code, line, still = while_running("window", mutex)
check("AppMutex: refused at the start, nothing changed", (1, WHOLE["2.4.0"], True), (code, line, still))
later = setup("2.4.1", flags_of={"larkspur.exe": "restartreplace", "engine.dll": "restartreplace"})
code, line, still = while_running("refuse", later, "/RESTARTEXITCODE=3010")
check("restartreplace on the program and its library, but it refuses to close: that comes first", (5, True), (code, still))
code, line, still = while_running("refuse", later, "/NOCLOSEAPPLICATIONS /RESTARTEXITCODE=3010")
check("the same with /NOCLOSEAPPLICATIONS", (3010, True), (code, still))
look("  afterwards", line)
look("  at the next restart", [f"{Path(a).name} -> {Path(b).name if b else '(deleted)'}" for a, b in pending(forget=True)])

# ----------------------------------------------------------------------------------------------------------------------------
title("6. For one user or for the machine, and what is left")
mine = setup("2.4.0", directives={"PrivilegesRequired": "lowest", "PrivilegesRequiredOverridesAllowed": "commandline"})
clean()
own = Path(os.environ["LOCALAPPDATA"], r"Programs\Larkspur")
check("PrivilegesRequired=lowest", (0, "larkspur 2.4.0 with engine 2.4.0", "no program", [("user", f"{APP_ID}_is1", "2.4.0")]),
      (install(mine), says(own / "larkspur.exe"), says(), records()))
check("then the same product for the machine: both", (0, 2), (install(p241), len(records())))
look("  in the list", records())
check("the user's uninstaller leaves the machine's copy alone", (0, "larkspur 2.4.1 with engine 2.4.1"), (uninstall(own), says()))
check("/ALLUSERS turns the first one into one for the machine", (0, "machine"), (clean(), install(mine, "/ALLUSERS"), records()[0][0])[1:])
fresh()
(HOME / "settings.ini").write_text("theme=dark ; the customer's\n")
(HOME / "larkspur.log").write_text("written by the program\n")
check("the uninstaller leaves what the program wrote, and takes changed settings", (0, ["larkspur.log"]), (uninstall(), list(files_there())))
fresh()
(HOME / "settings.ini").write_text("theme=dark ; the customer's\n")
check("an upgrade overwrites changed settings", (0, "2.4.1"), (install(p241), files_there()["settings.ini"]))
keep = setup("2.4.1", flags_of={"settings.ini": "onlyifdoesntexist uninsneveruninstall"})
fresh()
(HOME / "settings.ini").write_text("theme=dark ; the customer's\n")
check("onlyifdoesntexist uninsneveruninstall keeps them", (0, "?"), (install(keep), files_there()["settings.ini"]))
uninstall()
check("  but the uninstaller still has them on the list of 2.4.0", {}, files_there())
clean()
install(keep)
(HOME / "settings.ini").write_text("theme=dark ; the customer's\n")
uninstall()
check("  with the flag from the first version on, they stay", ["settings.ini"], list(files_there()))

print(f"\n{len(surprises)} surprises" + "".join(f"\n  {text}" for text in surprises))
