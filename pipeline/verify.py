"""Step 8, verify: downloads the release before anybody else can, and checks everything.

Takes in:       signed links, and the public key. Not the build folder, and no secret.
Leaves behind:  nothing. It agrees, or it stops the release.
Run again:      it only reads.
"""
import tempfile
from pathlib import Path

from pipeline.client import fetch
from pipeline.common import Stop, ask_version, git
from pipeline.manifest import check_file
from pipeline.sign import PUBLIC, open_signed


def check_release(run, address) -> int:
    """Is what lies at these addresses our release, whole and signed? Returns the number
    of files. `address` turns a file's name into a link, so the caller picks the door."""
    trusted = git(run.repo, "cat-file", "blob", f"{run.commit}:{PUBLIC}")
    signature = fetch(address("manifest.json.sig"))
    manifest = open_signed(fetch(address("manifest.json")), signature, trusted)
    if (manifest["version"], manifest["build"]) != (run.version, run.build):
        raise Stop(f"this is {manifest['version']}, build {manifest['build']}")
    with tempfile.TemporaryDirectory() as folder:
        for entry in manifest["files"]:
            data = fetch(address(entry["name"]), limit=entry["size"])
            check_file(entry, data)
            (Path(folder) / entry["name"]).write_bytes(data)
        said = ask_version(Path(folder) / run.program.name)
    if said != run.version_line():
        raise Stop(f"the downloaded zip says '{said}'")
    return len(manifest["files"])


def perform(run) -> str:
    count = check_release(run, lambda name: run.bucket.link("GET", run.prefix + name))
    return f"{count} files downloaded, all as signed, and the zip runs"
