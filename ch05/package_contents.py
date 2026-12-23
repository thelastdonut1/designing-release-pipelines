"""What is inside the new package that wasn't inside the last one, and the other way round?

Usage: python package_contents.py OLD NEW [NEWER ...] [--meant FILE]
Each package is a .zip, .tar.gz or .tgz, given as a local path or an https address, or it is a folder. (For an
installer, that is the folder that it fills on a clean machine.) Version numbers are cut out of the names inside,
so that larkspur_2.4.0/x and larkspur_2.4.1/x compare equal.
FILE holds the changes that somebody meant, as lines copied from this program's output. Exits with 1 if there
is a difference that isn't in it.
"""
import argparse, io, re, sys, tarfile, urllib.request, zipfile
from pathlib import Path

VERSION = re.compile(r"\d+\.\d+\.\d+")


def files(source):
    if Path(source).is_dir():
        return [file.relative_to(source).as_posix() for file in Path(source).rglob("*") if not file.is_dir()]
    if source.startswith("https://"):
        with urllib.request.urlopen(source, timeout=60) as reply:
            data = reply.read()
    else:
        data = Path(source).read_bytes()
    if source.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return [i.filename for i in archive.infolist() if not i.is_dir()]
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        return [m.name for m in archive if not m.isdir()]


def names(source):
    return {VERSION.sub("N", name) for name in files(source)}


def title(source):
    """The version in the package's own name, or else the whole name."""
    found = VERSION.search(source)
    return found.group() if found else source


def compare(old, new):
    """The differences, one line each: `added NAME` or `gone NAME`."""
    return [f"added {name}" for name in sorted(new - old)] + [f"gone {name}" for name in sorted(old - new)]


if __name__ == "__main__":
    ask = argparse.ArgumentParser()
    ask.add_argument("packages", nargs="+")
    ask.add_argument("--meant", type=Path)
    o = ask.parse_args()
    if len(o.packages) < 2:
        ask.error("it takes two packages, the old one first")
    meant = {line.strip() for line in o.meant.read_text(encoding="utf-8").splitlines()} if o.meant else set()
    packages = [(title(source), names(source)) for source in o.packages]
    surprise = False
    for (before, old), (after, new) in zip(packages, packages[1:]):
        changes = compare(old, new)
        print(f"{before} to {after}   {len(new)} files, {len(changes)} added or gone")
        for change in changes:
            print(f"    {change}" + "   (meant)" * (change in meant))
        surprise = surprise or not meant.issuperset(changes)
    sys.exit(surprise)
