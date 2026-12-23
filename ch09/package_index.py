"""One signature, thousands of packages: follow the hashes in a real Linux package index.

Standard library, plus the gpgv program and Ubuntu's public keys (both are on any Ubuntu machine).
Everything is fetched over plain HTTP on purpose.
"""
import hashlib, lzma, subprocess, sys, urllib.request
from pathlib import Path

SITE = "http://archive.ubuntu.com/ubuntu/"
KEYS = "/usr/share/keyrings/ubuntu-archive-keyring.gpg"
work = Path(sys.argv[1] if len(sys.argv) > 1 else "data")


def fetch(path: str) -> bytes:
    kept = work / path.replace("/", "_")
    if not kept.exists():
        kept.write_bytes(urllib.request.urlopen(SITE + path).read())
    return kept.read_bytes()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# 1. The signature covers one text file, and only the text gpgv hands back can be trusted.
fetch("dists/noble/InRelease")
checked = subprocess.run(["gpgv", "--keyring", KEYS, "--output", "-", work / "dists_noble_InRelease"],
                         capture_output=True, text=True)
assert checked.returncode == 0, checked.stderr
release = checked.stdout
print(next(l for l in checked.stderr.splitlines() if "Good signature" in l)[6:].split(" <")[0] + '"')

# 2. That file lists the hashes of the indexes.
listed = {}
for line in release.split("SHA256:\n")[1].splitlines():
    if not line.startswith(" "):
        break
    digest, size, path = line.split()
    listed[path] = digest
index_name = "main/binary-amd64/Packages.xz"
index = fetch("dists/noble/" + index_name)
print("files listed:   ", len(listed), " Packages.xz for amd64 matches:", sha256(index) == listed[index_name])

# 3. An index lists the hashes of the packages.
packages = {}
for entry in lzma.decompress(index).decode().strip().split("\n\n"):
    fields = dict(l.split(": ", 1) for l in entry.splitlines() if ": " in l and not l.startswith(" "))
    packages[fields["Package"]] = fields
hello = packages["hello"]
deb = fetch(hello["Filename"])
print("packages listed:", len(packages), "hello", hello["Version"], "matches:", sha256(deb) == hello["SHA256"])
