import shutil, zipfile
from pathlib import Path

SHELF = Path("shelf")                      # stands in for a shared drive


def build(source: Path, out: Path) -> Path:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(source.rglob("*.py")):
            z.write(file, file.relative_to(source))
    return out


def release(source: Path) -> None:
    SHELF.mkdir(exist_ok=True)
    shutil.copy(build(source, Path("larkspur.zip")), SHELF / "larkspur.zip")


def download() -> Path:
    return Path(shutil.copy(SHELF / "larkspur.zip", "downloaded.zip"))
