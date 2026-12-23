"""A channel store: releases that never change, and a few small files that point at them.

Two rules for writing, one for each kind of file:
  create()   the file appears whole, or the call fails because the name is taken   (things)
  replace()  the file changes in one step, whatever was there before               (pointers)
"""
import hashlib
import io
import json
import os
import tempfile
import time
import zipfile
from pathlib import Path

LIVE = {"updates": "https://updates.example.com/larkspur",
        "crash_reports": "https://crash.example.com/larkspur"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_beside(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(handle, "wb") as f:
        f.write(data)
    os.chmod(name, 0o644)                                  # mkstemp closes it to everybody else, web servers too
    return Path(name)


def create(path, data):
    temp = write_beside(path, data)
    try:
        os.link(temp, path)                                # fails if path exists
    finally:
        temp.unlink()


def patiently(action, *args):
    """On Windows, a file that is open or being replaced can be refused for a moment, or not be there. That passes."""
    for _ in range(500):
        try:
            return action(*args)
        except (PermissionError, FileNotFoundError):
            time.sleep(0.01)
    return action(*args)


def replace(path, data):
    patiently(os.replace, write_beside(path, data), path)


def build(version, settings=LIVE):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, text in (("larkspur.py", f"print('Larkspur {version}')\n"),
                           ("settings.json", json.dumps(settings))):
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 3                        # the same bytes on Windows (Chapter 3)
            z.writestr(entry, text)
    return out.getvalue()


def settings_in(package):
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        return json.loads(z.read("settings.json"))


class WrongSettings(Exception):
    pass


def check_settings(package):
    """Read the settings out of the finished file, not out of the build script."""
    wrong = {k: v for k, v in settings_in(package).items() if LIVE.get(k) != v}
    if wrong:
        raise WrongSettings(wrong)


class Channel:
    def __init__(self, shelf, name, checks=(check_settings,)):
        self.shelf, self.name, self.checks = Path(shelf), name, checks
        self.pointer = self.shelf / f"{name}.json"         # what customers read
        self.log = self.shelf / "history" / name           # one numbered file per move

    def now(self):
        return json.loads(patiently(self.pointer.read_text)) if self.pointer.exists() else None

    def history(self):
        return [json.loads(p.read_text()) for p in sorted(self.log.glob("*.json"))]

    def package(self, version):
        name = f"larkspur-{version}-win-x64.zip"
        return (self.shelf / "releases" / version / name).read_bytes()

    def move(self, version, seen, day):
        """Point this channel at a finished release. `seen` is the last move you knew about."""
        package = self.package(version)                    # it must already be there
        for check in self.checks:
            check(package)
        record = {"move": seen + 1, "day": day, "version": version, "sha256": sha256(package)}
        create(self.log / f"{seen + 1:04}.json", json.dumps(record).encode())
        while self.now() != self.history()[-1]:
            replace(self.pointer, json.dumps(self.history()[-1]).encode())


def publish(shelf, version, **settings):
    create(Path(shelf) / "releases" / version / f"larkspur-{version}-win-x64.zip",
           build(version, {**LIVE, **settings}))


def show(*channels):
    for c in channels:
        n = c.now()
        print(f"  {c.name + '.json':12} -> {n['version']}  {n['sha256'][:12]}  move {n['move']}")


def main():
    with tempfile.TemporaryDirectory() as shelf:
        beta, stable = Channel(shelf, "beta"), Channel(shelf, "stable")
        publish(shelf, "2.4.1")
        publish(shelf, "2.5.0")
        stable.move("2.4.1", seen=0, day="2026-02-02")
        beta.move("2.5.0", seen=0, day="2026-03-02")
        print("2.5.0 is in beta")
        show(beta, stable)

        seen = stable.now()["move"]                        # someone looks, then goes to lunch
        stable.move("2.5.0", seen=seen, day="2026-03-16")
        print("2.5.0 is promoted")
        show(beta, stable)

        print("someone else acts on what they saw before lunch")
        try:
            stable.move("2.4.1", seen=seen, day="2026-03-16")
        except FileExistsError:
            print(f"  refused: move {seen + 1} has already been made")

        day = "2026-03-09"
        then = [r for r in stable.history() if r["day"] <= day][-1]
        print(f"what was stable on {day}?\n  {then['version']}")
        print("stable.json, as a customer's copy reads it")
        print(" ", stable.pointer.read_text())


if __name__ == "__main__":
    main()
