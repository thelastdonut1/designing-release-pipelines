"""Step 7, upload: puts what will be public in a place that strangers can't read yet.

Takes in:       the manifest, its signature, and the files that customers may have.
Leaves behind:  the same files in the bucket, under releases/<version>/<build>/.
Run again:      a file that is there with the same bytes is fine. With other bytes: stop.

The build number in the prefix keeps attempts apart. Two attempts at one version can't mix
their files, and one that failed leaves files that nobody sees and that block nobody.
"""
import json

from pipeline.client import send
from pipeline.common import Stop


def perform(run) -> str:
    public = [entry["name"] for entry in json.loads(run.read("manifest.json"))["files"]]
    names = [*public, "manifest.json", "manifest.json.sig"]
    for name in names:
        run.bucket.create(run.prefix + name, run.read(name))
    status, _, _ = send("GET", f"{run.bucket.url}/{run.prefix}manifest.json")   # no link
    if status != 403:
        raise Stop(f"a stranger asked for the unpublished manifest and got {status}")
    return f"{len(names)} files in {run.prefix}, closed to strangers"
