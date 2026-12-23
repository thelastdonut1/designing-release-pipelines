"""The folder at the top of the chapter, tried on three stand-in files."""
import os, shutil, tempfile
from pathlib import Path


def keep_evidence(version: str) -> None:
    folder = Path("evidence") / version
    folder.mkdir(parents=True)
    for name in ["sbom.json", "tests.xml", "build.log"]:
        shutil.copy(name, folder / name)


if __name__ == "__main__":
    os.chdir(tempfile.mkdtemp())
    for name in ["sbom.json", "tests.xml", "build.log"]:
        Path(name).write_text(name)
    keep_evidence("2.4.1")
    print(sorted(str(p) for p in Path("evidence").rglob("*.*") if p.is_file()))
