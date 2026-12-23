"""A very silent Inno Setup installer that needs a restart, without /NORESTART. The manual says that it restarts the machine without asking.

The first time we tried this the machine was gone, and the log with it. So a program of ours runs beside it, in another folder. Windows asks
every program before it goes down. Ours writes that into its diary and says no, which keeps the machine alive for a while.
"""
import subprocess, time
from inno import setup, silently
from larkspur import DIARY, HOME, LAB, build, clean, records
from processes import Locked, Running, run

LAB.mkdir(exist_ok=True)
later = setup("2.4.1", flags_of={"help.txt": "restartreplace"})
clean()
print("2.4.0: exit code", run(silently(setup("2.4.0"))))
guard = Running(f'"{build("2.4.0")["larkspur.exe"]}" refuse')
time.sleep(3)
for words in ("/VERYSILENT /SUPPRESSMSGBOXES /NORESTART", "/VERYSILENT /SUPPRESSMSGBOXES"):
    with Locked(HOME / "help.txt"):
        code = run(silently(later, silent=words))
    time.sleep(5)
    print(f"{words}: exit code {code}, on record {records()[0][2]}\n    the diary of the program beside it: {DIARY.read_text().splitlines()}", flush=True)
    subprocess.run(["reg", "delete", r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager", "/v", "PendingFileRenameOperations", "/f"], capture_output=True)
