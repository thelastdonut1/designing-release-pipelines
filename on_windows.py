"""Chapter 8's updater on Windows: files that another program holds open, locks after a kill, and the company's network.

    pip install cryptography requests
    python on_windows.py            # as administrator, on a machine that you are going to throw away: it installs a test root

It imports the chapter's own programs. Nothing here replaces a system function, so every refusal comes from Windows.
"""
import contextlib, json, os, ssl, subprocess, sys, tempfile, threading, time, urllib.request, winreg
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "ch08"))
import company, disk, polite, slots

HOLD = "import sys, time; f = open(sys.argv[1], 'rb'); print('open', flush=True); time.sleep(float(sys.argv[2]))"
KEEP_LOCK = """import sys, time; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import disk
with disk.alone(Path(sys.argv[2])) as first: print(first, flush=True); time.sleep(600)"""


def other_program(code: str, *arguments) -> subprocess.Popen:
    """Start another process, and wait until it says that it has what it wants."""
    process = subprocess.Popen([sys.executable, "-c", code, *map(str, arguments)], stdout=subprocess.PIPE, text=True)
    process.said = process.stdout.readline().strip()
    return process


def said(action, *arguments) -> str:
    try:
        action(*arguments)
        return "done"
    except OSError as error:
        return f"{type(error).__name__}, Windows error {error.winerror}: {error.strerror}"


print(f"Windows {sys.getwindowsversion().build}, Python {sys.version.split()[0]}")
print("\n## A rename, while another program has a file open")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    root = Path(folder)
    (root / "staging").mkdir(); (root / "staging/larkspur.exe").write_bytes(b"new")
    holder = other_program(HOLD, root / "staging/larkspur.exe", 600)
    print("the folder with an open file gets its version name:", said(os.replace, root / "staging", root / "2.5.0"))
    (root / "state.json").write_text("{}"); (root / "state.new").write_text("{}")
    reader = other_program(HOLD, root / "state.json", 600)
    print("state.new over a state.json that somebody reads:   ", said(os.replace, root / "state.new", root / "state.json"))
    holder.kill(), reader.kill(), holder.wait(), reader.wait()

for patience, busy in ((30, 3), (4, 600)):
    disk.PATIENCE = patience
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        root = Path(folder); slots.save(root, slots.FRESH)
        files, holders = {"larkspur.exe": b"2.5.0" * 100_000, "words.db": b"w" * 60_000_000}, []

        def scan() -> None:                                   # another process, as soon as the first new file is there
            while not (root / "staging/words.db").exists():
                time.sleep(0.001)
            holders.append(other_program(HOLD, root / "staging/larkspur.exe", busy))

        scanner = threading.Thread(target=scan); scanner.start()
        write = disk.write
        def slow_write(path, data):                           # so that the scanner is there before the rename
            write(path, data)
            if path.name == "words.db": scanner.join()
        slots.write = slow_write
        began = time.monotonic()
        try:
            answer = f"slot complete: {slots.prepare(root, '2.5.0', files)}"
        except PermissionError as error:
            answer = f"couldn't install, will try again (Windows error {error.winerror})"
        print(f"prepare(), patience {patience:2} s, the file is held for {busy:3} s: {answer}, after {time.monotonic() - began:.1f} s; "
              f"failed {slots.load(root)['failed'] or 'none'}, slot there: {(root / '2.5.0').exists()}")
        slots.write = write
        for holder in holders:
            holder.kill(); holder.wait()
        disk.PATIENCE = 30
        print("   the same again, when nobody holds it:", slots.prepare(root, "2.5.0", files))

print("\n## Locks")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    lock = Path(folder, "update.lock")
    waits = []
    for _ in range(20):
        owner = other_program(KEEP_LOCK, Path(disk.__file__).parent, lock)
        with disk.alone(lock) as mine:
            taken = mine
        owner.kill()
        began = time.monotonic()
        while True:
            with disk.alone(lock) as mine:
                if mine:
                    break
            time.sleep(0.0005)
        waits.append(1000 * (time.monotonic() - began))
        owner.wait()
        assert owner.said == "True" and not taken
    print(f"20 owners killed. While they lived, nobody else got the lock. After the kill it was free within {max(waits):.0f} ms (median {sorted(waits)[10]:.0f})")

print("\n## The company's network, from Windows' own settings")
INTERNET = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"


@contextlib.contextmanager
def setting(**values):
    """Values in the place where the Settings window of Windows writes them, taken out again afterward."""
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, INTERNET, 0, winreg.KEY_ALL_ACCESS) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ, value)
        yield
        for name in values:
            winreg.DeleteValue(key, name) if name != "ProxyEnable" else winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 0)


with tempfile.TemporaryDirectory() as folder:
    authority, server = company.certificates(Path(folder))
    papers = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); papers.load_cert_chain(server)
    proxy = company.serve(company.Proxy)
    plain = f"http://127.0.0.1:{company.serve(company.Updates)}/latest.json"
    secure = f"https://localhost:{company.serve(type('SecureUpdates', (company.Updates,), {'papers': papers}))}/latest.json"
    with setting(ProxyEnable=1, ProxyServer=f"127.0.0.1:{proxy}"):
        print("urllib sees", urllib.request.getproxies())
        company.ask("a proxy from Windows' settings, with a password", plain)
    with setting(ProxyEnable=0, AutoConfigURL=f"http://127.0.0.1:{proxy}/proxy.pac"):
        print("with a script that chooses the proxy, urllib sees", urllib.request.getproxies(), "and goes there directly:")
        company.ask("", plain)
    company.ask("HTTPS signed again, Windows doesn't know the company", secure)
    added = subprocess.run(["certutil", "-f", "-addstore", "Root", str(authority)], capture_output=True, text=True)
    print("installing the company's authority: exit code", added.returncode)
    company.ask("the same, now it does", secure)
    company.ask("the same, but the requests library asks", secure, client="requests")
    subprocess.run(["certutil", "-delstore", "Root", "The company's own authority"], capture_output=True)
