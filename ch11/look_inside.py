"""List the Python packages that are really in a release, and the files whose names carry a word.

    python look_inside.py archive/larkspur-1.8.0-win-x64.zip
    python look_inside.py "C:/Program Files/Larkspur" webp

It opens a zip or a folder. For a release that came as an installer, that is the folder of an installed copy, or whatever a
tool has unpacked from the installer. Standard library only.
"""
import sys, zipfile
from email import message_from_bytes
from pathlib import Path


def files_of(place):
    """The name of every file in a zip or in a folder, and a function that reads it."""
    if Path(place).is_dir():
        for file in sorted(p for p in Path(place).rglob("*") if p.is_file()):
            yield file.relative_to(place).as_posix(), file.read_bytes
    else:
        with zipfile.ZipFile(place) as z:
            for name in z.namelist():
                yield name, lambda name=name: z.read(name)


def packages(place):
    for name, read in files_of(place):
        if name.endswith(".dist-info/METADATA"):
            about = message_from_bytes(read())
            yield about["Name"], about["Version"]


def files_named(place, word):
    return [name for name, _ in files_of(place) if word.lower() in name.lower()]


if __name__ == "__main__":
    place, word = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "webp"
    for name, version in packages(place):
        print(f"package  {name} {version}")
    for name in files_named(place, word):
        print(f"file     {name}")
