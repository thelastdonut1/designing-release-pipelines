"""Chapter 1's shelf again, with its habits written into the script.

    python shelf.py 2.4.1 5a05d59 larkspur.zip      version, commit, the file that was built

Standard library only. `shelf` and `backup` stand for two disks that don't fail together.
"""
import hashlib
import os
import sys
from pathlib import Path

SHELF, BACKUP = Path("shelf"), Path("backup")


def put(folder: Path, name: str, data: bytes) -> None:
    folder.mkdir(exist_ok=True)
    if not (folder / name).exists():                        # only if the name is free
        unfinished = folder / (name + ".part")
        unfinished.write_bytes(data)                        # a copy that breaks off
        os.rename(unfinished, folder / name)                # leaves the name free
    elif (folder / name).read_bytes() != data:              # the same bytes again are fine
        sys.exit(f"{name} is there already, with other bytes")


def release(version: str, commit: str, built: Path) -> None:
    name, data = f"larkspur-{version}-win-x64.zip", built.read_bytes()
    put(BACKUP, name, data)
    put(SHELF, name, data)
    record, line = SHELF / "releases.txt", f"{version} {commit} {sha256(data)}\n"
    record.touch()
    if line not in record.read_text():                      # which bytes that name means
        with open(record, "a") as file:
            file.write(line)
    (SHELF / "latest.new").write_text(version)
    os.replace(SHELF / "latest.new", SHELF / "latest.txt")  # last, and in one step


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    release(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
    print(f"{sys.argv[1]} is on the shelf, and latest.txt says so")
