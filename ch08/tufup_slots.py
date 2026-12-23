"""tufup checks and downloads, our slots replace and remember. Then the list of lies from checklist.py, against that pair.

    pip install tufup==0.10.0          (of October 4, 2025, the newest on PyPI on December 23, 2026)
    python tufup_slots.py

into_a_slot() takes the place of tufup's own last step, which is for Windows and macOS, so this runs on Linux too. Two people
sign each release here.
"""
import contextlib, io, itertools, json, logging, os, shutil, socketserver, tempfile, threading, warnings
from pathlib import Path

warnings.filterwarnings("ignore")                        # tufup 0.10.0 uses a call that Python 3.12 calls outdated
from tuf.api.exceptions import DownloadError, RepositoryError
from tufup.client import Client
from tufup.repo import Repository

import slots

os.chdir(tempfile.mkdtemp())                             # tufup keeps its settings in the current folder
WORK = Path.cwd()


# ---- the installed copy -------------------------------------------------------------
def into_a_slot(src_dir, dst_dir, version: str, **others) -> None:
    """tufup calls this when the new version has been checked and unpacked into src_dir."""
    if slots.prepare(Path(dst_dir), version, slots.contents(Path(src_dir))):
        slots.switch(Path(dst_dir), version)


def update(root: Path, memory: Path, site: str) -> str:
    client = Client("larkspur", app_install_dir=root, current_version=slots.load(root)["current"],
                    metadata_dir=memory, metadata_base_url=f"{site}/metadata/",
                    target_dir=memory, target_base_url=f"{site}/targets/", extract_dir=Path(tempfile.mkdtemp()))
    try:
        new = client.check_for_updates(patch=False)
        if new is None:
            return "no update" + (f", but its log says: {log.getvalue().strip()}" if log.getvalue() else "")
        if str(new.version) in slots.load(root)["failed"]:   # tufup knows nothing of our list, and would fetch it every time
            return f"{new.version} failed here: skip"
        client.download_and_apply_update(skip_confirmation=True, install=into_a_slot, version=str(new.version))
    except (DownloadError, RepositoryError) as error:
        return f"REFUSED: {type(error).__name__}"
    return f"installs {slots.load(root)['current']}"


log = io.StringIO()                                      # what tufup would write into your program's log
logging.getLogger("tufup.client").addHandler(handler := logging.StreamHandler(log))
handler.setLevel(logging.WARNING)
logging.getLogger("tufup.client").propagate = False
logging.getLogger("tufup.repo").setLevel(logging.ERROR)


# ---- the publisher ------------------------------------------------------------------
class Publisher:
    def __init__(self, name: str, signatures: int) -> None:
        self.folder = WORK / name
        people = ["ann", "ben"][:signatures]
        self.repo = Repository("larkspur", repo_dir=self.folder / "site", keys_dir=self.folder / "keys",
                               key_map={"root": ["root"], "targets": people, "snapshot": ["snapshot"], "timestamp": ["timestamp"]},
                               thresholds={"root": 1, "targets": signatures, "snapshot": 1, "timestamp": 1})
        self.repo.initialize()

    def release(self, version: str, keys: Path | None = None, days: int = 1) -> dict:
        """Everything on the web server after this release."""
        if version:
            bundle = self.folder / "build" / version
            bundle.mkdir(parents=True)
            (bundle / "larkspur.py").write_text(f"print('Larkspur {version}')\n")
            (bundle / "_internal").mkdir()               # as PyInstaller lays out a program
            (bundle / "_internal" / "engine.pyd").write_bytes(version.encode() * 1000)
            self.repo.add_bundle(bundle, version, skip_patch=True)
        self.repo.refresh_expiration_date("timestamp", days)
        self.repo.publish_changes([keys or self.folder / "keys"])
        site = self.folder / "site"
        return {file.relative_to(site).as_posix(): [file.read_bytes()] for file in site.rglob("*") if file.is_file()}


class Web(socketserver.BaseRequestHandler):
    files: dict = {}

    def handle(self) -> None:
        name = self.request.recv(4096).split()[1].decode().strip("/")
        pieces = self.files.get(name)
        with contextlib.suppress(OSError):
            self.request.sendall(b"HTTP/1.1 200 OK\r\n\r\n" if pieces else b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")
            for piece in pieces or []:
                self.request.sendall(piece)


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = allow_reuse_address = True


def copy_of(ours: Publisher, seen: dict) -> tuple[Path, Path]:
    """A customer's 2.4.3 that has looked for updates while the server held `seen`."""
    root, memory = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    slots.save(root, {**slots.FRESH, "current": "2.4.3", "good": "2.4.3"})
    slots.prepare(root, "2.4.3", {"larkspur.py": b"print('Larkspur 2.4.3')"})
    shutil.copy(ours.folder / "site/metadata/root.json", memory / "root.json")
    Web.files = seen
    update(root, memory, SITE)
    return root, memory


def report(what: str, ours: Publisher, seen: dict, served: dict) -> None:
    root, memory = copy_of(ours, seen)
    log.truncate(0), log.seek(0)
    Web.files = served
    print(f"{what:40}{update(root, memory, SITE)}", flush=True)


if __name__ == "__main__":
    server = Server(("127.0.0.1", 0), Web)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    SITE = f"http://127.0.0.1:{server.server_address[1]}"
    ours, theirs = Publisher("two", signatures=2), Publisher("strangers", signatures=2)
    last_month, last_week = ours.release("2.4.2"), ours.release("2.4.3")
    today = ours.release("2.5.0")
    program = "targets/larkspur-2.5.0.tar.gz"
    report("today's release", ours, last_week, today)
    report("one byte of the program changed", ours, last_week, {**today, program: [today[program][0][:-1] + b"X"]})
    report("signed with other keys", ours, last_week, theirs.release("6.6.6"))
    report("2.4.2 under today's name", ours, last_week, {**today, program: today["targets/larkspur-2.4.2.tar.gz"]})
    report("today's list of files, an old snapshot", ours, last_week, {**today, "metadata/snapshot.json": last_month["metadata/snapshot.json"]})
    report("last month's answer again", ours, last_week, last_month)
    report("a file that never ends", ours, last_week, {**today, program: itertools.repeat(b"x" * 65536)})
    report("today's answer, two days later", ours, last_week, ours.release("", days=-1))
    one_key = shutil.copytree(ours.folder / "keys", WORK / "stolen", ignore=shutil.ignore_patterns("ben*"))
    report("one of the two keys stolen", ours, last_week, ours.release("6.6.6", keys=one_key))
    root, memory = copy_of(ours, last_week)
    Web.files = today
    update(root, memory, SITE)
    for _ in range(3):                                       # two tries, and the way back
        slots.start(root, lambda slot: slot.name == "2.4.3")
    print(f"{"today's again, after it crashed here":40}{update(root, memory, SITE)}")
    server.shutdown()
