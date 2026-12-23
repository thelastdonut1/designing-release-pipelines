"""One tag, one tree of files, two archives. Then the archives opened and hashed again.

    python archive_twice.py path/to/repository v2.8.0.8      needs git, 2.38 or later, and gzip

Before version 2.38, "git archive" handed its tar file to the separate gzip program. Since then it uses a
compressor of its own. This asks for both, which is what changed on GitHub on January 30, 2023.
Git for Windows also gives text files other line endings, in an archive too, unless autocrlf is off.
"""
import gzip, hashlib, subprocess, sys

repo, tag = sys.argv[1:3]
for title, command in (("Git's own compressor", "git archive gzip"), ("the gzip program", "gzip -cn")):
    archive = subprocess.run(["git", "-C", repo, "-c", "core.autocrlf=false", "-c", f"tar.tar.gz.command={command}",
                              "archive", "--format=tar.gz", "--prefix=source/", tag],
                             capture_output=True, check=True).stdout
    inside = hashlib.sha256(gzip.decompress(archive)).hexdigest()
    print(f"{title:21}{len(archive):>12,} bytes  {hashlib.sha256(archive).hexdigest()[:12]}...  "
          f"unpacked {inside[:12]}...")
