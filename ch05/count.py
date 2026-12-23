"""Are exactly the expected files here? For the one job that publishes, before anything goes out.

Usage: python count.py VERSION FOLDER [LIST]
  VERSION   2.4.1, or the tag: v2.4.1, viewer/v2.4.1
  FOLDER    where the job has gathered the files
  LIST      a file in the repository, expected.txt by default: one name per line, {version} for the number
Exits with 1 if a file is missing, empty or not on the list.
"""
import sys
from pathlib import Path


def compare(version, folder, listing="expected.txt"):
    """What is missing (an empty file counts as missing), and what nobody expects."""
    names = Path(listing).read_text(encoding="utf-8").replace("{version}", version)
    expected = {name.strip() for name in names.splitlines()} - {""}
    sizes = {f.name: f.is_file() and f.stat().st_size for f in Path(folder).iterdir()}
    missing = {name for name in expected if not sizes.get(name)}
    return missing, set(sizes) - expected


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    version, folder, *listing = sys.argv[1:]
    missing, extra = compare(version.rpartition("/")[2].removeprefix("v"), folder, *listing)
    for title, group in (("missing or empty", missing), ("nobody expects", extra)):
        for name in sorted(group):
            print(f"{title}: {name}")
    if missing or extra:
        sys.exit(1)
    found = len(list(Path(folder).iterdir()))
    print(f"{found} files, all of them expected")
    sys.exit(found == 0)                    # an empty list and an empty folder agree, and that isn't a release
