"""List what is in a release tarball but not in the Git tag it is supposed to come from.

    git clone https://github.com/tukaani-project/xz
    (download xz-5.6.2.tar.gz from the project's release page)
    python tarball_vs_tag.py xz v5.6.2 xz-5.6.2.tar.gz

Nothing from the tarball is unpacked or run.
"""
import subprocess, sys, tarfile

repo, tag, tarball = sys.argv[1:4]
listing = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", "-z", tag],
                         check=True, capture_output=True, text=True).stdout
in_tag = set(listing.strip("\0").split("\0"))
with tarfile.open(tarball) as t:
    in_tarball = {m.name.split("/", 1)[1] for m in t if m.isfile()}

extra = sorted(in_tarball - in_tag)
print(f"{len(in_tarball)} files in the tarball, {len(extra)} of them not in the tag")
for name in extra:
    print("  ", name)
