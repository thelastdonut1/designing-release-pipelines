"""Step 5, manifest: one small file that ties the others together.

Takes in:       a folder with a zip, build record, SBOM and test report for each platform.
Leaves behind:  manifest.json: commit, build, and every file's name, size and SHA-256.
Run again:      the same files give the same manifest.

Here separate files become one release, so here they are counted and compared. A test
report isn't for everybody, because it can name customers and plans. The manifest has its
hash, under "private", and the report itself goes to the evidence and nowhere else.

This needs only the standard library, because the GitHub workflow uses it too:

    python -m pipeline.manifest make FOLDER VERSION COMMIT BUILD PLATFORM...
    python -m pipeline.manifest check FOLDER
"""
import json
import sys
from pathlib import Path

from pipeline.common import Stop, platform_name, sha256, to_json

KINDS = (".zip", ".build.json", ".cdx.json", ".test.json")
PRIVATE = ".test.json"


def make(folder: Path, version: str, commit: str, build: str, platforms: list) -> bytes:
    names = {(platform, kind): f"larkspur-{version}-{platform}{kind}"
             for platform in platforms for kind in KINDS}
    expected = set(names.values())
    found = {path.name for path in folder.iterdir()} - {"manifest.json"}
    if found != expected:
        raise Stop(f"missing: {sorted(expected - found)}. "
                   f"Not planned: {sorted(found - expected)}")

    files = {name: (folder / name).read_bytes() for name in sorted(expected)}
    for platform in platforms:
        zipped, *records = (files[names[platform, kind]] for kind in KINDS)
        built, listed, tested = (json.loads(record) for record in records)
        facts = [built[name] for name in ("version", "commit", "build", "platform")]
        if facts != [version, commit, build, platform]:
            raise Stop(f"the {platform} files say that they are {' '.join(facts)}")
        if not (sha256(zipped) == built["output"]["sha256"] == tested["tested"]["sha256"]
                == listed["metadata"]["component"]["hashes"][0]["content"]):
            raise Stop(f"the {platform} zip is not the one built, tested and listed")
    entries = [{"name": name, "size": len(data), "sha256": sha256(data)}
               for name, data in files.items()]
    return to_json({
        "product": "larkspur", "version": version, "commit": commit, "build": build,
        "files": [entry for entry in entries if not entry["name"].endswith(PRIVATE)],
        "private": [entry for entry in entries if entry["name"].endswith(PRIVATE)]})


def check_file(entry: dict, data: bytes) -> None:
    """Is this the file that the manifest means?"""
    if len(data) != entry["size"] or sha256(data) != entry["sha256"]:
        raise Stop(f"{entry['name']} is not the released file\n         its sha256 is "
                   f"{sha256(data)[:16]}..., and should be {entry['sha256'][:16]}...")


def perform(run) -> str:
    run.write("manifest.json", make(run.files, run.version, run.commit, run.build,
                                    [platform_name()]))
    return f"{len(KINDS)} files tied to commit {run.commit[:12]} and build {run.build}"


if __name__ == "__main__":
    action, folder, *facts = sys.argv[1:]
    manifest = Path(folder) / "manifest.json"
    try:
        if action == "make":
            manifest.write_bytes(make(manifest.parent, *facts[:3], facts[3:]))
        for entry in json.loads(manifest.read_bytes())["files"]:
            check_file(entry, (manifest.parent / entry["name"]).read_bytes())
            print(f"{entry['sha256']}  {entry['name']}")
    except Stop as reason:
        sys.exit(f"STOPPED  {reason}")
