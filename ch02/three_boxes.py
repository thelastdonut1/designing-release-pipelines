"""Hash some packages, and the program called gh inside each of them.

    python three_boxes.py gh_2.89.0_linux_amd64.tar.gz gh_2.89.0_linux_amd64.deb gh_2.89.0_linux_amd64.rpm

The files are on https://github.com/cli/cli/releases/tag/v2.89.0
"""
import hashlib, sys
from pathlib import Path
from packages import contents

for path in map(Path, sys.argv[1:]):
    package = hashlib.sha256(path.read_bytes()).hexdigest()
    program = next(hashlib.sha256(data).hexdigest() for name, data in contents(path) if name.endswith("bin/gh"))
    print(f"{path.name:32} {package[:16]}...   gh inside: {program[:16]}...")
