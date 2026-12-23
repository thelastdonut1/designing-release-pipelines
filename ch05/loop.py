"""The simplest publisher there is: copy the new files over the old ones."""
import shutil
from pathlib import Path

DIST, SHELF = Path("dist"), Path("shelf")
FILES = ["win-x64.zip", "setup.exe", "linux-x64.tar.gz", "sbom.json", "notes.md", "SHA256SUMS"]

for folder, version in ((DIST, "2.4.1"), (SHELF, "2.4.0")):
    folder.mkdir(exist_ok=True)
    for name in FILES:
        (folder / name).write_text(f"{version} {name}")

for name in FILES:
    shutil.copy(DIST / name, SHELF / name)

print({(SHELF / name).read_text().split()[0] for name in FILES})
