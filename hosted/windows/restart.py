"""Does a silent upgrade without /norestart really restart the computer? This one is expected to end the machine it runs on."""
import subprocess, time, winreg
from larkspur import HOME, LAB, clean, machine, package

LAB.mkdir(exist_ok=True)
clean()
old, new = package("2.4.0"), package("2.4.1")
subprocess.run(["msiexec", "/i", str(old), "/quiet", "/norestart"])
with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\Installer") as key:
    winreg.SetValueEx(key, "DisableAutomaticApplicationShutdown", 0, winreg.REG_DWORD, 1)      # so that the file stays in use
subprocess.Popen([HOME / "larkspur.exe", "window"], creationflags=subprocess.DETACHED_PROCESS)
time.sleep(3)
print(time.strftime("%H:%M:%S"), "the program is running; now: msiexec /package larkspur-2.4.1.msi /quiet", flush=True)
code = subprocess.run(["msiexec", "/package", str(new), "/quiet", "/log", str(LAB / "restart.log")]).returncode
print(time.strftime("%H:%M:%S"), "exit code", code, "|", machine(), flush=True)
for line in (LAB / "restart.log").read_text(encoding="utf-16", errors="replace").splitlines():
    if "restart" in line.lower() or "reboot" in line.lower():
        print("    log:", line[:200], flush=True)
for n in range(120):
    print(time.strftime("%H:%M:%S"), "still here", flush=True)
    time.sleep(1)
