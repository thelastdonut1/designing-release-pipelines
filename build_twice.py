"""Build something twice under different conditions and say whether the results match.

    python build_twice.py SOURCE_FOLDER OUTPUT -- COMMAND ...

OUTPUT is the file or the folder that the command makes. The source is copied into two folders, its Git repository
included, but without the files that Git ignores: leftovers of an earlier build could hide a difference. (If the command
then misses a file, such as a .spec file, your repository doesn't have it either.) The command runs in each folder, with
a different folder name, user name, language, time zone, umask and random seed, and at a different time.
Exit code 1: not the same.

    python build_twice.py . dist -- python repeatable.py pyinstaller --clean larkspur.spec
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

FIRST = {"folder": "a", "umask": 0o022,
         "env": {"USER": "ana", "LOGNAME": "ana", "USERNAME": "ana", "TZ": "GMT+12", "LC_ALL": "C", "PYTHONHASHSEED": "1"}}
SECOND = {"folder": "somewhere/much/deeper", "umask": 0o002,
          "env": {"USER": "ben", "LOGNAME": "ben", "USERNAME": "ben", "TZ": "GMT-14", "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": "2"}}


def build(home: Path, source: Path, output: str, command: list[str], how: dict) -> dict[str, bytes]:
    root = home / how["folder"]
    shutil.copytree(source, root, ignore=shutil.ignore_patterns("__pycache__"))
    if (root / ".git").exists():
        subprocess.run(["git", "clean", "-fdXq"], cwd=root, check=True)
    made = root / output
    shutil.rmtree(made) if made.is_dir() else made.unlink(missing_ok=True)
    before = os.umask(how["umask"])
    try:
        subprocess.run(command, cwd=root, env={**os.environ, **how["env"]}, check=True, stdout=subprocess.DEVNULL)
    finally:
        os.umask(before)
    if os.name == "nt" and not made.exists():
        made = made.with_name(made.name + ".exe")        # compilers add the ending by themselves there
    if not made.is_dir():
        return {output: made.read_bytes()}
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in made.rglob("*") if f.is_file()}


def only_in(a: bytes, b: bytes, limit: int = 4) -> list[str]:
    """Readable text that is in one file and not in the other: usually enough to find the leak."""
    texts = lambda x: dict.fromkeys(s.decode() for s in re.findall(rb"[ -~]{6,}", x))
    there = texts(b)
    return [s for s in texts(a) if s not in there][:limit]


if __name__ == "__main__":
    cut = sys.argv.index("--")
    source, output, command = Path(sys.argv[1]), sys.argv[2], sys.argv[cut + 1:]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:       # Windows won't delete Git's read-only files
        a = build(Path(t), source, output, command, FIRST)
        time.sleep(2.1)                                  # zip files count in steps of two seconds
        b = build(Path(t), source, output, command, SECOND)
        if a == b:
            print(f"same: {output}", f"{len(a)} files" if len(a) > 1 else hashlib.sha256(*a.values()).hexdigest()[:16])
            sys.exit(0)
        for file in sorted(a.keys() | b.keys()):
            if file not in a or file not in b:
                print(f"in one build only: {file}")
            elif a[file] != b[file]:
                print(f"different: {file} has {len(a[file])} bytes, then {len(b[file])}")
                for name, this, other in (("first", a[file], b[file]), ("second", b[file], a[file])):
                    for s in only_in(this, other):
                        print(f"  only in the {name}: {s.replace(t, '...')[:70]}")
        sys.exit(1)
