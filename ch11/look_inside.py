"""Open an archived release and list the Python packages that are really in it."""
import sys, zipfile
from email import message_from_bytes


def packages(archive):
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if name.endswith(".dist-info/METADATA"):
                about = message_from_bytes(z.read(name))
                yield about["Name"], about["Version"]


def files_named(archive, word):
    with zipfile.ZipFile(archive) as z:
        return [n for n in z.namelist() if word in n.lower()]


if __name__ == "__main__":
    for name, version in packages(sys.argv[1]):
        print(f"package  {name} {version}")
    for name in files_named(sys.argv[1], "webp"):
        print(f"file     {name}")
