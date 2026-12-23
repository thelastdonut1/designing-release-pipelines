"""What is inside the new package that wasn't inside the last one, and the other way round?

Usage: python package_contents.py OLD NEW [NEWER ...]
Each package is a .zip, .tar.gz or .tgz, given as a local path or an https address. Version numbers are cut
out of the names inside, so that larkspur_2.4.0/x and larkspur_2.4.1/x compare equal. Exits with 1 if any
list differs from the one before it.
"""
import io, re, sys, tarfile, urllib.request, zipfile
from pathlib import Path

VERSION = re.compile(r"\d+\.\d+\.\d+")


def names(source):
    if source.startswith("https://"):
        with urllib.request.urlopen(source, timeout=60) as reply:
            data = reply.read()
    else:
        data = Path(source).read_bytes()
    if source.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            found = [i.filename for i in archive.infolist() if not i.is_dir()]
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            found = [m.name for m in archive if not m.isdir()]
    return {VERSION.sub("N", name) for name in found}


def compare(old, new):
    return sorted(new - old), sorted(old - new)


if __name__ == "__main__":
    packages = [(VERSION.search(source).group(), names(source)) for source in sys.argv[1:]]
    differs = False
    for (before, old), (after, new) in zip(packages, packages[1:]):
        added, gone = compare(old, new)
        print(f"{before} to {after}   {len(new)} files, {len(added)} added, {len(gone)} gone")
        for title, group in (("added", added), ("gone", gone)):
            for name in group:
                print(f"    {title:5} {name}")
        differs = differs or bool(added or gone)
    sys.exit(differs)
