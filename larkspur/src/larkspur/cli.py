"""The command line: larkspur FOLDER, or larkspur --version."""
import argparse
import hashlib
from collections import defaultdict
from pathlib import Path

from tabulate import tabulate

from larkspur import __version__

try:
    from larkspur._build import BUILD, COMMIT       # written into the zip by the build
except ImportError:
    BUILD = COMMIT = "none"                         # running from a checkout


def duplicates(folder: Path) -> list[tuple[int, list[Path]]]:
    """Groups of files with the same contents: (size, paths), most wasted space first."""
    same_size, same_bytes = defaultdict(list), defaultdict(list)
    for path in sorted(folder.rglob("*")):
        if path.is_file() and not path.is_symlink():
            same_size[path.stat().st_size].append(path)
    for size, paths in same_size.items():
        if size and len(paths) > 1:                 # only equal sizes are worth reading
            for path in paths:
                with path.open("rb") as file:
                    digest = hashlib.file_digest(file, "sha256").digest()
                same_bytes[size, digest].append(path)
    groups = [(size, paths) for (size, _), paths in same_bytes.items() if len(paths) > 1]
    return sorted(groups, key=lambda group: -group[0] * (len(group[1]) - 1))


def main() -> int:
    parser = argparse.ArgumentParser(prog="larkspur", description="Finds duplicate files.")
    parser.add_argument("folder", type=Path)
    about = f"larkspur {__version__} (commit {COMMIT[:12]}, build {BUILD})"
    parser.add_argument("--version", action="version", version=about)
    folder = parser.parse_args().folder
    if not folder.is_dir():
        parser.error(f"{folder} is not a folder")
    rows = []
    for size, paths in duplicates(folder):
        names = "\n".join(str(path.relative_to(folder)) for path in paths)
        rows.append((size * (len(paths) - 1), len(paths), names))
    headers = ["bytes wasted", "copies", "files"]
    print(tabulate(rows, headers) if rows else "no duplicates")
    return 0
