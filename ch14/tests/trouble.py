"""Runs the pipeline while something goes wrong. The first argument says what:

    forget:build    die when `build` has done its work, just before that is remembered
    upload:3        die when the bucket has just stored its third file
    moment:17       die at the 17th moment at which something on the disk has changed.
                    moment:0 lets the run live, and says how many such moments it had
    edit:sign       somebody edits the test report when `sign` has been written down
    deaf            the bucket does each write, and hangs up the first time without a word
    late:3          strangers get the index of before three more times, as from a cache
    together:DIR    wait with the write that publishes until another run is waiting too

Dying means os._exit: no `finally`, no end of a `with` block, nothing gets tidied up.
"""
import os
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, os.getcwd())

from pipeline import __main__ as command_line                               # noqa: E402
from pipeline import bucket, client, run                                    # noqa: E402

DEAD = 86
trouble, _, detail = sys.argv.pop(1).partition(":")
passed = []


def around(owner, name: str, before=lambda *_: None, after=lambda *_: None) -> None:
    """Replace a function by one that also calls `before` and `after`."""
    real = getattr(owner, name)

    def replacement(*arguments, **options):
        before(*arguments)
        result = real(*arguments, **options)
        after(*arguments)
        return result
    setattr(owner, name, replacement)


def moment(*_) -> None:
    passed.append(1)
    if len(passed) == int(detail):
        os._exit(DEAD)


if trouble == "forget":
    def forget(_, step: str, said: str) -> None:
        if step == detail:
            os._exit(DEAD)
    around(run.Run, "finish", before=forget)

elif trouble == "edit":
    def edit(self, step: str, said: str) -> None:
        if step == detail:
            report = self.files / f"{self.name}.test.json"
            report.write_bytes(report.read_bytes().replace(b"OK", b"Fine"))
    around(run.Run, "finish", after=edit)

elif trouble == "upload":
    around(os, "link", after=moment)

elif trouble == "moment":
    write_bytes = Path.write_bytes

    def half(path: Path, data: bytes) -> None:
        if not path.is_absolute():                          # ours, and not a temporary one
            write_bytes(path, data[:len(data) // 2])
            moment()

    def answered(method: str, *_) -> None:
        if method == "PUT":                                 # reading leaves no trace
            moment()

    around(Path, "write_bytes", before=half)                # half a file
    around(os, "replace", before=moment, after=moment)      # it gets its name on the disk
    around(os, "link", before=moment, after=moment)         # and in the bucket
    around(client, "send", after=answered)                  # an answer that nobody reads
    around(zipfile.ZipFile, "writestr", after=moment)       # half a zip

elif trouble == "deaf":
    answer, met = bucket.Handler.answer, set()

    def hang_up_once(self, *what) -> None:
        name = self.path.split("?")[0]
        if self.command == "PUT" and name not in met:
            met.add(name)                                   # written, but we don't say so
        else:
            answer(self, *what)
    bucket.Handler.answer = hang_up_once

elif trouble == "late":
    current = bucket.Handler.do_GET

    def from_a_cache(self) -> None:
        key, owner = self.who_asks()
        if key != bucket.INDEX or owner or len(passed) == int(detail):
            return current(self)
        passed.append(1)
        store = self.server.store
        before = store.folder(key) / str(store.newest(key)[0] - 1)
        if before.exists():
            return self.answer(200, before.read_bytes())
        self.answer(404, b"NoSuchKey")
    bucket.Handler.do_GET = from_a_cache

elif trouble == "together":
    def wait(_, method: str, key: str, *rest) -> None:
        if (method, key) == ("PUT", bucket.INDEX):
            Path(detail, str(os.getpid())).touch()
            while len(os.listdir(detail)) < 2:
                time.sleep(0.01)
    around(client.Bucket, "request", before=wait)

else:
    sys.exit(f"no such trouble: {trouble}")

code = command_line.main()
if (trouble, detail) == ("moment", "0"):
    print(f"{len(passed)} moments")
sys.exit(code)
