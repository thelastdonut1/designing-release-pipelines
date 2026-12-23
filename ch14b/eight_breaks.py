"""Chapter 1 broke twenty lines of Python in eight ways. The same eight, done to ../ch14.

    python eight_breaks.py

Needs Git and the one library in ../ch14/pipeline/requirements.lock. It works on throwaway
copies and changes nothing in ../ch14. Commits, builds and hashes are new on every run.
Every line on the right comes from looking, so a wrong result prints something else.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(temporary: Path) -> None:
    lab = temporary / "ch14"
    shutil.copytree(HERE.parent / "ch14", lab, ignore=shutil.ignore_patterns(
        "work", ".venv", ".git", "__pycache__", "release-key.pub"))
    sys.path.insert(0, str(lab / "tests"))
    from practice import new_practice

    from pipeline.bucket import serve
    from pipeline.client import Bucket, send
    from pipeline.common import Stop, git, sha256, to_json

    class Later:
        """new_practice wants somebody to tidy up later. The temporary folder does."""
        todo = []
        addCleanup = todo.append

    here, lines = new_practice(Later), {}
    bucket, store = here.work / "bucket", here.store
    here.commit("2.4.0")
    here.pipeline("release", "2.4.0")
    here.commit("2.4.1")
    commit = git(here.folder, "rev-parse", "HEAD").decode().strip()

    # 2. Clone one commit twice, a few seconds apart, and build both with one build number.
    hashes = []
    for name in ("clone_a", "clone_b"):
        clone = temporary / name
        git(here.folder, "clone", "--quiet", str(here.folder), str(clone))
        shutil.copytree(here.work / "wheels", clone / "work" / "wheels")
        subprocess.run([sys.executable, "-m", "pipeline", "release", "2.4.1", "--until",
                        "build", "--build", "20261222-1"], cwd=clone, check=True,
                       capture_output=True)
        zipped = next((clone / "work/runs/2.4.1/files").glob("*.zip"))
        hashes.append(sha256(zipped.read_bytes())[:12])
        time.sleep(2)
    lines[2] = "build one commit twice", " and ".join(hashes)

    # 4. Cut the release off after two files. 2.4.0 is out already.
    here.pipeline("release", "2.4.1", trouble="upload:2", code=86)
    said = here.pipeline("get", "beta").splitlines()[-1]
    lines[4] = "cut it off after two files", f"customers get {said.split(' (')[0]}"

    # 5. Strangers read what isn't published and write what is. Then we overwrite it.
    build = json.loads((here.work / "runs/2.4.1/progress.json").read_bytes())["build"]
    uploaded = next(path.name for path in bucket.iterdir() if build in path.name)
    old = here.index()["releases"]["2.4.0"]["prefix"] + "manifest.json"
    with serve(bucket) as (url, secret):
        read = send("GET", f"{url}/{uploaded.removesuffix('.versions')}")[0]
        write = send("PUT", f"{url}/{old}", b"evil", {"If-None-Match": "*"})[0]
        try:
            Bucket(url, secret).create(old, b"evil")
            ours = "WORKED"
        except Stop:
            ours = "is refused"
    lines[5] = ("let strangers read and write",
                f"{read} and {write}, and our own overwrite {ours}")

    # 6. The bucket does every write and hangs up the first time without a word.
    here.pipeline("release", "2.4.1", trouble="deaf")
    prefix = here.index()["releases"]["2.4.1"]["prefix"]
    stored = {sum(version.name.isdigit() for version in folder.iterdir())
              for folder in bucket.glob(f"*{build}*")}
    lines[6] = ("lose the reply to every write",
                f"released, and every file stored {'once' if stored == {1} else stored}")

    # 1. Somebody moves the tag. What does a customer's copy say, and what do we do?
    said = here.pipeline("get", "beta").splitlines()[-1]
    here.commit("2.4.1", "moved")
    refused = here.pipeline("release", "2.4.1", code=1).splitlines()[-1]
    named = "right" if f"commit {commit[:12]}," in said else "WRONG"
    then = "stops" if "v2.4.1 is now" in refused else "GOES ON"
    lines[1] = "move the tag", f"the copy names the {named} commit, and the next run {then}"

    # 7. Swap the program, and the hash beside it, behind the bucket's back.
    manifest = json.loads(store.newest(prefix + "manifest.json")[1])
    entry = next(e for e in manifest["files"] if e["name"].endswith(".zip"))
    program = store.newest(prefix + entry["name"])[1]
    entry.update(size=4, sha256=sha256(b"evil"))
    for name, data in ((entry["name"], b"evil"), ("manifest.json", to_json(manifest))):
        (store.folder(prefix + name) / "1").write_bytes(data)
    said = here.pipeline("get", "beta", code=1).strip()
    lines[7] = "swap the file and its hash", said.replace("STOPPED ", "refused:")

    # 3. Throw away the machine that built it. Only the bucket is left.
    shutil.rmtree(here.work / "runs")
    evidence = {version: release["prefix"].replace("releases/", "evidence/", 1)
                for version, release in here.index()["releases"].items()}
    name = entry["name"].replace(".zip", ".test.json")
    test = json.loads(store.newest(evidence["2.4.1"] + name)[1])
    which = "this" if test["tested"]["sha256"] == sha256(program) else "ANOTHER"
    lines[3] = ("lose the build machine",
                f"the archive has {test['tests']} test results for {which} zip")

    # 8. A library is in the news. Ask the parts list of every release.
    found = []
    for version, place in evidence.items():
        name = entry["name"].replace("2.4.1", version).replace(".zip", ".cdx.json")
        parts = json.loads(store.newest(place + name)[1])["components"]
        found += [version for part in parts if part["name"] == "tabulate"]
    lines[8] = "ask who has the library", f"tabulate is in {' and '.join(found)}"

    for number in sorted(lines):
        print(f"{lines[number][0]:31}{lines[number][1]}")


if __name__ == "__main__":
    os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        main(Path(folder))
