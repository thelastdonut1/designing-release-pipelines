"""Does a silent upgrade without /norestart really restart the computer? This one is expected to end the machine it runs on."""
import subprocess, time
from larkspur import HOME, LAB, clean, machine, package

LAB.mkdir(exist_ok=True)
clean()
old, new = package("2.4.0"), package("2.4.1")
subprocess.run(["msiexec", "/i", str(old), "/quiet", "/norestart"])
subprocess.Popen([HOME / "larkspur.exe", "hold"], creationflags=subprocess.DETACHED_PROCESS)      # won't close, and holds a file
time.sleep(3)
print(time.strftime("%H:%M:%S"), "the program is running; now: msiexec /package larkspur-2.4.1.msi /quiet", flush=True)
code = subprocess.run(["msiexec", "/package", str(new), "/quiet", "/log", str(LAB / "restart.log")]).returncode
print(time.strftime("%H:%M:%S"), "exit code", code, "|", machine(), flush=True)
for line in (LAB / "restart.log").read_text(encoding="utf-16", errors="replace").splitlines():
    if "restart" in line.lower() or "reboot" in line.lower():
        print("    log:", line[:200], flush=True)
def watch(seconds):
    for n in range(0, seconds, 5):
        print(time.strftime("%H:%M:%S"), "still here", flush=True)
        time.sleep(5)


watch(60)
print(time.strftime("%H:%M:%S"), "now with /forcerestart", flush=True)
code = subprocess.run(["msiexec", "/x", str(new), "/quiet", "/forcerestart"]).returncode
print(time.strftime("%H:%M:%S"), "exit code", code, flush=True)
watch(120)
