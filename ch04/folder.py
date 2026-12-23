"""What 'may write' means in an ordinary folder. Linux or macOS; run as root to try a second user."""
import os, sys, tempfile, threading, time
from pathlib import Path

if os.name == "nt":
    sys.exit("The permission test needs Linux or macOS.")

with tempfile.TemporaryDirectory() as home:
    share = Path(home, "releases")
    share.mkdir()
    os.chmod(share, 0o777)                       # everyone may add files
    setup = share / "setup.exe"
    setup.write_bytes(b"installer bytes")
    os.chmod(setup, 0o444)                       # nobody may write to this one
    os.chdir(share)
    child = os.fork()
    if child == 0:                               # a colleague who does not own the file
        if os.getuid() == 0:
            os.setgid(65534); os.setuid(65534)
        try:
            open("setup.exe", "wb")
        except PermissionError as e:
            print("write into it:", e.strerror)
        os.remove("setup.exe")
        Path("setup.exe").write_bytes(b"other bytes")
        print("delete it and add another: done")
        os._exit(0)
    os.waitpid(child, 0)
    print("customers now get:", setup.read_bytes())

    setup.unlink(); setup.write_bytes(b"installer bytes"); os.chmod(setup, 0o444)
    os.chmod(share, 0o1777)                      # the sticky bit: only a file's owner may delete it
    child = os.fork()
    if child == 0:
        if os.getuid() == 0:
            os.setgid(65534); os.setuid(65534)
        try:
            os.remove("setup.exe")
            print("sticky folder, delete it: done")
        except PermissionError as e:
            print("sticky folder, delete it:", e.strerror)
        os._exit(0)
    os.waitpid(child, 0)

    size, target = 400_000_000, share / "larkspur.iso"

    def copy_in():                               # in pieces, as copying programs do
        with open(target, "wb") as f:
            for _ in range(160):
                f.write(b"x" * (size // 160))

    seen = set()
    writer = threading.Thread(target=copy_in)
    writer.start()
    while writer.is_alive():
        if target.exists():
            seen.add(target.stat().st_size)
        time.sleep(0.001)
    writer.join()
    part = sorted(s for s in seen if 0 < s < size)
    print(f"while one {size:,} byte file was copied in, a reader saw {len(part)} other sizes,",
          f"for example {part[len(part) // 2]:,}" if part else "")
    os.chdir("/")
