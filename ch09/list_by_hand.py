"""'One list for a small project', typed the way a person would type it. minisign asks for its password on a real terminal.

    python list_by_hand.py path/to/minisign       # we used 2.0.1, built from source. Linux and macOS only

Prints the publisher's three commands and the customer's two, each with its answer. Everything happens in a new folder, and the
home folder is a made-up one, so your own minisign key isn't touched.
"""
import os, pty, select, shutil, sys, tempfile, time
from pathlib import Path

PROGRAM = str(Path(shutil.which(sys.argv[1] if len(sys.argv) > 1 else "minisign") or sys.argv[1]).resolve())
WORK = Path(tempfile.mkdtemp())
RELEASE, CUSTOMER, HOME = WORK / "release", WORK / "customer", WORK / "home"


def typed(command: str, folder: Path, password: str = "") -> None:
    """Run a shell line in a terminal of its own, answer each question for a password, and print what appears."""
    print("$", command, flush=True)
    process, terminal = pty.fork()
    if process == 0:
        os.chdir(folder)
        here = {**os.environ, "HOME": str(HOME), "PATH": str(WORK / "bin") + ":" + os.environ["PATH"]}
        here.pop("MINISIGN_CONFIG_DIR", None)
        os.execvpe("sh", ["sh", "-c", command], here)
    said = b""
    while select.select([terminal], [], [], 60)[0]:
        try:
            piece = os.read(terminal, 4096)
        except OSError:                                  # the program has ended
            break
        if not piece:
            break
        said += piece
        if password and said.rstrip().endswith(b":"):
            time.sleep(0.2)
            os.write(terminal, password.encode() + b"\n")
            said += b"\n"
    code = os.waitstatus_to_exitcode(os.waitpid(process, 0)[1])
    print(said.decode().replace("\r\n", "\n").strip() + f"\n(exit code {code})\n")


for folder in (RELEASE, CUSTOMER, HOME, WORK / "bin"):
    folder.mkdir()
(WORK / "bin" / "minisign").symlink_to(PROGRAM)
for name in ("larkspur-2.4.1-setup.exe", "larkspur-2.4.1-win-x64.zip"):
    (RELEASE / name).write_bytes(name.encode() * 1000)

typed("minisign -G", WORK, "correct horse")
typed("sha256sum larkspur-2.4.1-* > SHA256SUMS", RELEASE)
typed('minisign -S -m SHA256SUMS -t "Larkspur 2.4.1"', RELEASE, "correct horse")

print("---- the customer, who has fetched the installer and not the zip\n")
for name in ("SHA256SUMS", "SHA256SUMS.minisig2", "larkspur-2.4.1-setup.exe"):
    shutil.copy(RELEASE / name, CUSTOMER)
key = (WORK / "minisign2.pub").read_text().splitlines()[-1]
typed(f"minisign -V -m SHA256SUMS -P {key}", CUSTOMER)
typed("sha256sum -c --ignore-missing SHA256SUMS", CUSTOMER)
