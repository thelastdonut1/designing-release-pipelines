"""The files of a release, for the programs that publish it to the stand-in."""
import tempfile
from contextlib import contextmanager
from pathlib import Path

FILES = ["win-x64.zip", "setup.exe", "linux-x64.tar.gz", "sbom.json", "notes.md", "SHA256SUMS"]


@contextmanager
def dist(files=FILES):
    """A folder with the files of Larkspur 2.4.1 in it."""
    with tempfile.TemporaryDirectory() as folder:
        for name in files:
            (Path(folder) / f"larkspur-2.4.1-{name}").write_text(f"contents of {name}\n")
        yield folder

