"""Publish Larkspur (made up) in five steps, keeping a record so that a later run can carry on.

    python release.py WORLD                       release into the folder WORLD, or carry on
    python release.py WORLD --record after        keep the record in one of the ways that go wrong
    python release.py WORLD --die 7               die, without warning, at the 7th dangerous moment
    python release.py WORLD --answer yes|no       a person says whether the announcement went out

WORLD stands in for the places a release goes to:
    registry/     takes a file name once, for ever; a second upload is refused
    page/         a release page; creating the same one twice is refused
    latest.json   the pointer that customers' copies read
    outbox/       one file per announcement; a sent mail can't be looked up or taken back
"""
import argparse, hashlib, json, os, pathlib, shutil, signal, sys, time

VERSION = "2.4.1"
fatal, moments = None, 0


class Refused(Exception): "The destination said no."
class InDoubt(Exception): "Only a person can find out whether this step happened."


def moment():
    """A place where the machine could die. With --die N it does, at the Nth one."""
    global moments
    moments += 1
    if moments == fatal:
        if hasattr(signal, "SIGKILL"):
            os.kill(os.getpid(), signal.SIGKILL)      # no handlers, no cleanup, no goodbye
        os._exit(137)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_folder(folder):
    """A new name is on the disk only once its folder is. (Windows has no such call.)"""
    if os.name == "posix":
        handle = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(handle)
        finally:
            os.close(handle)


class Record:
    """An append-only file, one JSON object per line. It says where to carry on, and later, what happened.

    Every line that says "done" names the built file by its hash, so the record is about particular bytes."""

    def __init__(self, path):
        self.path = path
        data = path.read_bytes() if path.exists() else b""
        whole = data[:data.rfind(b"\n") + 1]          # a half-written last line never happened
        if whole != data:
            moment()
            os.truncate(path, len(whole))             # cut it off: a rewrite that dies would lose every line
            moment()
        self.state, self.sha256 = {}, None
        for line in whole.splitlines():
            entry = json.loads(line)
            self.state[entry["step"]] = entry["state"]
            self.sha256 = entry.get("sha256", self.sha256)

    def write(self, step, state, sha256=None):
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        entry = {"at": now, "step": step, "state": state}
        if sha256:
            entry["sha256"] = sha256
        line = json.dumps(entry) + "\n"
        with open(self.path, "a") as f:
            f.write(line[:len(line) // 2]); f.flush()
            moment()                                  # a machine can die halfway through a line
            f.write(line[len(line) // 2:]); f.flush()
            os.fsync(f.fileno())                      # on the disk, not only in memory
        sync_folder(self.path.parent)
        self.state[step] = state


class Steps:
    """Each step has a way to do it and, where there is one, a way to look whether it happened."""

    def __init__(self, world):
        self.world, self.file = world, world / "work" / f"larkspur-{VERSION}.zip"
        for folder in ("work", "registry", "page", "outbox"):
            (world / folder).mkdir(parents=True, exist_ok=True)

    def do(self, name):
        moment()
        getattr(self, name)()
        moment()

    def happened(self, name):
        return getattr(self, name + "_happened")()

    def sha256(self):
        """The hash of the built file, or None if there isn't one."""
        return sha256(self.file) if self.file.exists() else None

    def _put_once(self, shelf):
        target = self.world / shelf / self.file.name
        if target.exists():
            raise Refused(f"{shelf}: {self.file.name} already exists")
        shutil.copy(self.file, target.with_suffix(".tmp"))
        os.replace(target.with_suffix(".tmp"), target)   # the file is there or it isn't, never half

    def _is_there(self, shelf):
        target = self.world / shelf / self.file.name
        if target.exists() and sha256(target) != sha256(self.file):
            raise Refused(f"{shelf}: {self.file.name} exists with different contents")
        return target.exists()

    def build(self):
        with open(self.file, "w") as f:
            f.write(f"larkspur {VERSION} built at {time.time_ns()}"); f.flush()
            os.fsync(f.fileno())                      # the record will vouch for it, so it goes to the disk first
        sync_folder(self.file.parent)
    def build_happened(self): return False               # nobody has seen it: just build again

    def upload(self):          self._put_once("registry")
    def upload_happened(self): return self._is_there("registry")

    def page(self):          self._put_once("page")
    def page_happened(self): return self._is_there("page")

    def latest(self):          (self.world / "latest.json").write_text(json.dumps({"version": VERSION}))
    def latest_happened(self): return False              # doing it twice changes nothing

    def announce(self):          (self.world / "outbox" / f"{time.time_ns()}.eml").write_text(VERSION)
    def announce_happened(self): raise InDoubt("announce")


STEPS = ["build", "upload", "page", "latest", "announce"]


def release(steps, record):
    if record.state.get("build") == "done" and record.sha256 != steps.sha256():
        raise Refused("the built file isn't the one in the record")
    for name in STEPS:
        state = record.state.get(name)
        if state == "done":
            print(name, "already done")
            continue
        if state == "started" and steps.happened(name):   # we died in here: look before acting
            print(name, "was interrupted, but it had happened")
        else:
            record.write(name, "started")
            steps.do(name)
            print(name, "done")
        record.write(name, "done", steps.sha256())


def release_with_one_note(steps, record, when):
    """The two simple ways, for comparison: write "done" before the step, or after it."""
    for name in STEPS:
        if record.state.get(name) == "done":
            print(name, "already done")
            continue
        if when == "before":
            record.write(name, "done")
        steps.do(name)
        if when == "after":
            record.write(name, "done")
        print(name, "done")


def release_with_no_note(steps):
    for name in STEPS:
        steps.do(name)
        print(name, "done")


def main():
    global fatal
    p = argparse.ArgumentParser()
    p.add_argument("world", type=pathlib.Path)
    p.add_argument("--record", choices=["none", "before", "after", "both"], default="both")
    p.add_argument("--die", type=int)
    p.add_argument("--answer", choices=["yes", "no"])
    p.add_argument("--count", action="store_true", help="print the number of dangerous moments")
    args = p.parse_args()
    fatal = args.die
    steps = Steps(args.world)
    record = Record(args.world / "record.jsonl")
    if args.answer:
        steps.announce_happened = lambda: args.answer == "yes"
    try:
        if args.record == "both":
            release(steps, record)
        elif args.record == "none":
            release_with_no_note(steps)
        else:
            release_with_one_note(steps, record, args.record)
    except Refused as error:
        sys.exit(f"stopped: {error}")
    except InDoubt as step:
        print(f"{step} was interrupted, and I can't find out whether it happened.")
        print("Look for yourself, then run this again with --answer yes or --answer no.")
        sys.exit(3)
    print(f"{VERSION} is released.")
    if args.count:
        print(moments)


if __name__ == "__main__":
    main()
