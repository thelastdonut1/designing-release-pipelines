"""One attempt to release one version, and the memory that lets a killed attempt go on.

    work/runs/2.4.1/progress.json   what is finished, when, and the hash of each file made
    work/runs/2.4.1/files/          those files: the release, and what is kept about it

progress.json is replaced as a whole after each finished step. A step that was killed
before that moment runs again from its start, so every step must be harmless to repeat.
"""
import json
import secrets
import time
from pathlib import Path

from pipeline.client import Bucket
from pipeline.common import (
    Stop, now, platform_name, replace_file, sha256, tagged_commit, to_json)


class Run:
    def __init__(self, repo: Path, work: Path, bucket: Bucket, version: str, build: str,
                 patience: float):
        self.repo, self.work, self.bucket, self.version = repo, work, bucket, version
        self.patience = patience            # how long to look for it from outside
        self.files = work / "runs" / version / "files"
        self.memory = work / "runs" / version / "progress.json"
        if self.memory.exists():
            self.state = json.loads(self.memory.read_bytes())
            if build not in ("", self.state["build"]):
                raise Stop(f"build {self.state['build']} of {version} is not finished yet")
            for leftover in self.files.glob("*.unfinished"):    # a kill during a write
                leftover.unlink()
        else:
            fresh = time.strftime("%Y%m%d-%H%M%S-", time.gmtime()) + secrets.token_hex(3)
            self.state = {"version": version, "commit": tagged_commit(repo, version),
                          "build": build or fresh, "started": now(), "finished": {}}
            self.files.mkdir(parents=True, exist_ok=True)
            replace_file(self.memory, to_json(self.state))
        self.commit, self.build = self.state["commit"], self.state["build"]
        self.name = f"larkspur-{version}-{platform_name()}"     # files start like this
        self.program = self.files / f"{self.name}.zip"
        self.prefix = f"releases/{version}/{self.build}/"       # its place in the bucket

    def read(self, name: str) -> bytes:
        return (self.files / name).read_bytes()

    def write(self, name: str, data: bytes) -> None:
        replace_file(self.files / name, data)

    def version_line(self) -> str:
        """What the finished program must say about itself."""
        return f"larkspur {self.version} (commit {self.commit[:12]}, build {self.build})"

    def finish(self, step: str, said: str) -> None:
        """Remember that a step is done, what it said, and a hash of each file it left."""
        done = self.state["finished"]
        known = {name for earlier in done.values() for name in earlier["files"]}
        new = {path.name: sha256(path.read_bytes())
               for path in sorted(self.files.iterdir()) if path.name not in known}
        done[step] = {"at": now(), "said": said, "files": new}
        replace_file(self.memory, to_json(self.state))

    def check_files(self) -> None:
        """The files of finished steps must still be the ones that those steps made."""
        for step, done in self.state["finished"].items():
            for name, digest in done["files"].items():
                if not (self.files / name).exists() or sha256(self.read(name)) != digest:
                    raise Stop(f"{name} is not the file that {step} made. Put that back, "
                               f"or delete {self.memory.parent} if nothing is public yet")
