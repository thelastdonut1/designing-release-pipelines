"""An installer that nobody watches: started as the system account, as an administrator's tools do it. And two related questions:
who may change a program's files afterwards, and what a log keeps.

    python system_account.py          needs an administrator, on a Windows machine that you are going to throw away
"""
import ctypes, os, secrets, subprocess, time
from pathlib import Path
from larkspur import DIARY, HOME, LAB, clean, compile_program, machine, package, path_entries, records, say_version

TRY = Path(r"C:\try")
FAMILY_FOLDER = "Larkspur for me"


def as_the_system(command: str, limit=60) -> str:
    """Run one command as the system account, with the scheduler that every Windows has. Returns the exit code."""
    subprocess.run(["schtasks", "/create", "/tn", "larkspur", "/sc", "once", "/st", "23:59", "/ru", "SYSTEM", "/tr", command, "/f"],
                   check=True, capture_output=True)
    subprocess.run(["schtasks", "/run", "/tn", "larkspur"], check=True, capture_output=True)
    until = time.monotonic() + limit
    while time.monotonic() < until:
        time.sleep(2)
        said = subprocess.run(["schtasks", "/query", "/tn", "larkspur", "/v", "/fo", "list"], capture_output=True, text=True).stdout
        facts = dict(line.split(":", 1) for line in said.splitlines() if ":" in line)
        if facts["Status"].strip() == "Ready":
            return facts["Last Result"].strip()
    return f"still running after {limit} seconds"


def title(text):
    print(f"\n## {text}", flush=True)


def write_as(user: str, password: str, file: Path) -> str:
    """Try to change a file as another user, without starting a program."""
    token, windows, kernel = ctypes.c_void_p(), ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32")
    if not windows.LogonUserW(user, ".", password, 3, 0, ctypes.byref(token)):                       # 3: a network logon
        return f"could not log on: {ctypes.FormatError(ctypes.get_last_error())}"
    if not windows.ImpersonateLoggedOnUser(token):
        return f"could not act as that user: {ctypes.FormatError(ctypes.get_last_error())}"
    try:
        with open(file, "r+b") as opened:
            opened.write(b"XX")
        return "changed it"
    except OSError as error:
        return f"refused ({error.strerror})"
    finally:
        windows.RevertToSelf()
        kernel.CloseHandle(token)


LAB.mkdir(exist_ok=True)
TRY.mkdir(exist_ok=True)
clean()
print("this program runs as", subprocess.run(["whoami"], capture_output=True, text=True).stdout.strip(), "in session",
      subprocess.run(["powershell", "-NoProfile", "-c", "(Get-Process -Id $PID).SessionId"], capture_output=True, text=True).stdout.strip())

title("A package for the whole machine, installed by the system account")
p240, p241 = package("2.4.0"), package("2.4.1")
print("exit code", as_the_system(f"msiexec /i {p240} /quiet /norestart /log {TRY}\\install.log"), "|", machine())

title("The same for an upgrade, while a user has the program open. It closes when it is told to")
clean()
subprocess.run(["msiexec", "/i", str(p240), "/quiet", "/norestart"])
running = subprocess.Popen([HOME / "larkspur.exe", "window"], creationflags=subprocess.DETACHED_PROCESS)
time.sleep(3)
print("exit code", as_the_system(f"msiexec /i {p241} /quiet /norestart /l*v {TRY}\\upgrade.log"), "|", machine())
print("the program that was open is", "still running" if running.poll() is None else "closed", "| its diary:",
      " / ".join(DIARY.read_text().split("\n")[:-1]))
for line in (TRY / "upgrade.log").read_text(encoding="utf-16", errors="replace").splitlines():
    if "RESTART MANAGER" in line or "Info 1603" in line or "Info 1903" in line:
        print("   log:", line.split("]: ")[-1].split("]:")[-1][:200])
subprocess.run(["taskkill", "/F", "/IM", "larkspur.exe"], capture_output=True)

title("The same with an Inno Setup installer")
clean()
compiler = Path(os.environ["ProgramFiles(x86)"], r"Inno Setup 6\ISCC.exe")
if compiler.exists():
    setups = {}
    for version in ("2.4.0", "2.4.1"):
        script = TRY / f"larkspur-{version}.iss"
        script.write_text(f"""[Setup]
AppId=Larkspur-7C1E
AppName=Larkspur
AppVersion={version}
DefaultDirName={{commonpf64}}\\Larkspur
OutputDir={TRY}
OutputBaseFilename=larkspur-{version}-setup
[Files]
Source: "{compile_program(version)}"; DestDir: "{{app}}"
""")
        subprocess.run([compiler, "/Q", script], check=True)
        setups[version] = TRY / f"larkspur-{version}-setup.exe"
    silent = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART"
    subprocess.run([setups["2.4.0"], *silent.split()], check=True)
    for who, how in (("the same user", lambda command: subprocess.run(command).returncode), ("the system account", as_the_system)):
        DIARY.unlink(missing_ok=True)
        running = subprocess.Popen([HOME / "larkspur.exe", "window"], creationflags=subprocess.DETACHED_PROCESS)
        time.sleep(3)
        code = how(f"{setups['2.4.1']} {silent} /LOG={TRY}\\setup.log")
        print(f"started by {who}: exit code {code}, the program on the disk is {say_version()}, the one that was open is",
              "still running" if running.poll() is None else "closed", "| its diary:", " / ".join(DIARY.read_text().split("\n")[:-1]))
        for line in (TRY / "setup.log").read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if any(word in line for word in ("RestartManager", "in use", "failed", "Rolling", "rolling", "will be restarted", "Defaulting")):
                print("   log:", line[26:200])
        subprocess.run(["taskkill", "/F", "/IM", "larkspur.exe"], capture_output=True)
        subprocess.run([setups["2.4.0"], *silent.split()])
        if say_version() != "2.4.0":                         # a program with a higher number inside stays, so start again from nothing
            subprocess.run([HOME / "unins000.exe", *silent.split()])
            time.sleep(5)
            subprocess.run([setups["2.4.0"], *silent.split()])
    subprocess.run([HOME / "unins000.exe", *silent.split()])
    time.sleep(5)

title("A package for one user, installed by the system account")
clean()
mine = package("2.4.0", per_user=True, folder=FAMILY_FOLDER)
print("exit code", as_the_system(f"msiexec /i {mine} /quiet /norestart"))
profile = Path(os.environ["SystemRoot"], r"System32\config\systemprofile")
for place in (Path(os.environ["LOCALAPPDATA"]), profile / r"AppData\Local"):
    folder = place / FAMILY_FOLDER
    print(f"   {folder}:", ", ".join(sorted(f.name for f in folder.glob("*"))) or "not there")
print("   this user's list of programs:", list(records().values()) or "nothing", "| on this user's PATH:", path_entries() or "nothing")
as_the_system(f"msiexec /x {mine} /quiet /norestart")

title("An installer step that shows a message, silently and as the system account")
clean()
(TRY / "thanks.ps1").write_text("""Add-Type -Name Native -Namespace Windows -MemberDefinition @'
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int MessageBoxW(IntPtr owner, string text, string title, uint kind);
'@
[Windows.Native]::MessageBoxW(0, 'Thank you for installing Larkspur', 'Larkspur', 0)
exit 0
""")
asking = package("2.4.0", actions=[("Thanks", 3106, rf"powershell -NoProfile -ExecutionPolicy Bypass -File {TRY}\thanks.ps1", 6000, "NOT REMOVE")])
print("exit code", as_the_system(f"msiexec /i {asking} /quiet /norestart", limit=120))
subprocess.run(["taskkill", "/F", "/IM", "powershell.exe"], capture_output=True)
time.sleep(10)
print("after we ended the message by hand:", machine())
subprocess.run(["schtasks", "/delete", "/tn", "larkspur", "/f"], capture_output=True)

title("Who may change the program's files")
clean()
user, password = "visitor", "Aa1!" + secrets.token_hex(5)                     # net user asks a question above 14 characters
subprocess.run(["net", "user", user, password, "/add"], check=True, capture_output=True)
for folder in (HOME, Path(r"C:\Larkspur")):
    code = subprocess.run(f'msiexec /i "{p241}" /quiet /norestart' + (f' INSTALLDIR="{folder}"' if folder != HOME else "")).returncode
    print(f"{folder}: installed with exit code {code}, says {say_version(folder)}")
    said = subprocess.run(["icacls", str(folder)], capture_output=True, text=True).stdout.replace(str(folder), "").splitlines()
    for line in said:
        if any(who in line for who in ("Users", "Everyone")):
            print("   ", line.strip())
    print("    an ordinary user tries to change larkspur.exe:", write_as(user, password, folder / "larkspur.exe"))
    subprocess.run(f'msiexec /x "{p241}" /quiet /norestart')
subprocess.run(["net", "user", user, "/delete"], capture_output=True)

title("A license code on the command line")
clean()
subprocess.run(f'msiexec /i "{p241}" /quiet /norestart /log {TRY}\\code.log LICENSE=AAAA-BBBB-CCCC')
lines = [line for line in (TRY / "code.log").read_text(encoding="utf-16", errors="replace").splitlines() if "AAAA-BBBB-CCCC" in line]
print("lines of install.log that have it:", len(lines))
for line in lines:
    print("   ", line.split("]: ")[-1].split("]:")[-1][:160])
clean()
