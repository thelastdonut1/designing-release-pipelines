"""Does a silent upgrade without /norestart really restart the computer? Run this only on a machine that you can lose.

A program is running that won't close and holds a data file open, so the engine can't finish without a restart. To have
time to report, we try to call every restart off again (shutdown /a) while the installation runs.
"""
import subprocess, threading, time
from larkspur import HOME, LAB, clean, machine, package

called_off, finished = [], threading.Event()


def say(*words):
    print(time.strftime("%H:%M:%S"), *words, flush=True)


def call_off():
    while not finished.is_set():
        if subprocess.run(["shutdown", "/a"], capture_output=True).returncode == 0:
            called_off.append(time.strftime("%H:%M:%S"))
        time.sleep(0.02)


def try_command(*command):
    say("now:", " ".join(command[:1] + command[1:2]), "larkspur.msi", *command[3:])
    code = subprocess.run([*command, "/log", str(LAB / "restart.log")]).returncode
    say("exit code", code, "|", machine(), "| restarts called off:", called_off)
    for line in (LAB / "restart.log").read_text(encoding="utf-16", errors="replace").splitlines():
        if "restart" in line.lower() or "reboot" in line.lower():
            say("   log:", line[:220])
    time.sleep(15)
    say("still here; restarts called off:", called_off)
    asked = subprocess.run(["powershell", "-NoProfile", "-c", "Get-WinEvent -FilterHashtable @{LogName='System'; Id=1074} -MaxEvents 3 | ForEach-Object Message"],
                           capture_output=True, text=True).stdout
    say("event log, who asked for a restart:", " ".join(asked.split())[:700] or "nobody")


LAB.mkdir(exist_ok=True)
clean()
old, new = package("2.4.0"), package("2.4.1")
subprocess.run(["msiexec", "/i", str(old), "/quiet", "/norestart"])
subprocess.Popen([HOME / "larkspur.exe", "hold"], creationflags=subprocess.DETACHED_PROCESS)
time.sleep(3)
threading.Thread(target=call_off, daemon=True).start()
try_command("msiexec", "/package", str(new), "/quiet")
try_command("msiexec", "/fa", str(new), "/quiet", "/forcerestart")
finished.set()
