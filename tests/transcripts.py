"""Prints what the pipeline says when it works, when it is killed and when it refuses.

    python tests/transcripts.py

The commit, the build number and the hashes are new every time, because the commit contains a
new public key, and every build gets a new number.
"""
import json
import shutil
import tempfile
from pathlib import Path

from practice import INDEX, new_practice

from pipeline.bucket import serve
from pipeline.client import send
from pipeline.common import platform_name, sha256, to_json


class Later:
    todo = []
    addCleanup = todo.append


def show(practice, *arguments: str, trouble: str = "", note: str = "") -> str:
    process = practice.start(*arguments, trouble=trouble)
    output = process.communicate()[0]
    print(f"$ python -m pipeline {' '.join(arguments)}{note}\n{output.rstrip()}")
    print("[killed]\n" if process.returncode == 86 else f"[exit {process.returncode}]\n")
    return output


def title(text: str) -> None:
    print(f"\n=== {text}\n")


title("A full run")
practice = new_practice(Later, "2.4.1")
show(practice, "release", "2.4.1")
show(practice, "promote", "2.4.1")
show(practice, "get", "stable")
show(practice, "release", "2.4.1", note="      # once more")
print(practice.store.newest(INDEX)[1].decode())

title("Killed during the uploads, and again just after publishing")
practice = new_practice(Later, "2.4.1")
show(practice, "release", "2.4.1", trouble="upload:3")
uploaded = [p for p in (practice.work / "bucket").iterdir() if (p / "1").exists()]
print(f"({len(uploaded)} of 5 files are in the bucket, and there is no {INDEX})\n")
show(practice, "release", "2.4.1", trouble="forget:publish")
beta = practice.index()["channels"]["beta"]
print(f"(beta is {beta}, and the pipeline doesn't know it yet)\n")
show(practice, "release", "2.4.1")

title("A cache that shows strangers the old index, for a while and for ever")
practice = new_practice(Later, "2.4.0")
practice.pipeline("release", "2.4.0")
practice.commit("2.4.1")
show(practice, "release", "2.4.1", trouble="late:2")
practice.commit("2.4.2")
show(practice, "release", "2.4.2", "--patience", "5", trouble="late:99")
show(practice, "release", "2.4.2", note="      # when the cache is repaired")

title("A fix for an old line")
practice = new_practice(Later)
for version in ("2.3.0", "2.4.1"):
    practice.commit(version)
    practice.pipeline("release", version)
    practice.pipeline("promote", version)
practice.commit("2.3.1", "the fix alone")
show(practice, "release", "2.3.1")
show(practice, "promote", "2.3.1")
show(practice, "get", "stable")
show(practice, "get", "2.3", "--into", "work/stays-on-2.3")

title("Two machines, two commits, one version")
first, second = new_practice(Later), new_practice(Later)
for name in ("work/signing-key.pem", "release-key.pub"):
    shutil.copy(first.folder / name, second.folder / name)
first.commit("2.4.1", "as planned")
second.commit("2.4.1", "with one more fix")
with tempfile.TemporaryDirectory() as meeting_point:
    shared = ("--bucket", str(first.work / "bucket"), "release", "2.4.1")
    runs = [machine.start(*shared, trouble=f"together:{meeting_point}")
            for machine in (first, second)]
    for name, run in zip(("first", "second"), runs):
        print(f"{name} machine:\n{run.communicate()[0]}[exit {run.returncode}]\n")

title("What `check` refuses")
practice = new_practice(Later, "2.4.1")
show(practice, "release", "2.4.2")
(practice.folder / "larkspur" / "notes.txt").touch()
show(practice, "release", "2.4.1", note="      # with a forgotten file")
(practice.folder / "larkspur" / "notes.txt").unlink()
show(practice, "release", "2.4.1")
shutil.rmtree(practice.work / "runs")
show(practice, "release", "2.4.1", note="      # from a new folder")

title("What `get` refuses")
practice = new_practice(Later)
for version in ("2.4.0", "2.4.1"):
    practice.commit(version)
    practice.pipeline("release", version)
show(practice, "get", "beta")
old, new = (practice.index()["releases"][v]["prefix"] for v in ("2.4.0", "2.4.1"))
program = f"larkspur-2.4.1-{platform_name()}.zip"
bucket, saved = practice.work / "bucket", practice.work / "saved"
shutil.copytree(bucket, saved)
stored = lambda key: practice.store.newest(key)[1]


def overwrite(key: str, data: bytes) -> None:
    number, _ = practice.store.newest(key)
    (practice.store.folder(key) / str(number)).write_bytes(data)


def attack(name: str, *changes: tuple[str, bytes]) -> None:
    for key, data in changes:
        overwrite(key, data)
    print(f"# {name}")
    show(practice, "get", "beta")
    shutil.rmtree(bucket)
    shutil.copytree(saved, bucket)


flipped = bytearray(stored(new + program))
flipped[len(flipped) // 2] ^= 1
attack("one bit flipped in the middle of the zip", (new + program, bytes(flipped)))
attack("the zip of 2.4.0 under the name of 2.4.1",
       (new + program, stored(old + program.replace("2.4.1", "2.4.0"))))
manifest = json.loads(stored(new + "manifest.json"))
listed = next(entry for entry in manifest["files"] if entry["name"] == program)
listed.update(size=4, sha256=sha256(b"evil"))
attack("another zip, and a manifest with its hash",
       (new + program, b"evil"), (new + "manifest.json", to_json(manifest)))
other = new_practice(Later, "2.4.1")
other.pipeline("release", "2.4.1")
theirs = other.index()["releases"]["2.4.1"]["prefix"]
attack("a complete release, signed with another key", *(
    (new + name, other.store.newest(theirs + name)[1])
    for name in (program, "manifest.json", "manifest.json.sig")))
attack("the beta channel pointed back at 2.4.0, which is genuine",
       (INDEX, stored(INDEX).replace(b'"beta": "2.4.1"', b'"beta": "2.4.0"')))
attack("the signed manifest of 2.4.0 in the place of 2.4.1's", *(
    (new + name, stored(old + name)) for name in ("manifest.json", "manifest.json.sig")))

title("What a stranger sees before and after publishing")
practice = new_practice(Later, "2.4.1")
for step in ("verify", "archive"):
    practice.pipeline("release", "2.4.1", "--until", step)
    state = json.loads((practice.work / "runs/2.4.1/progress.json").read_bytes())
    key = f"releases/2.4.1/{state['build']}/manifest.json"
    with serve(practice.work / "bucket") as (url, _):
        for path in (INDEX, key):
            status, _, body = send("GET", f"{url}/{path}")
            print(f"after {step:7} GET {path}: {status} {body.decode().splitlines()[0]}")

for tidy_up in Later.todo:
    tidy_up()
