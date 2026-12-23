"""Build something twice under different conditions and say whether the results match.

    python3 build_twice.py SOURCE_FOLDER OUTPUT -- COMMAND ...

The source is copied into two folders. The command runs in each, with a different folder name, user
name, language, time zone, umask and random seed, and at a different time. Exit code 1: not the same.
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

FIRST = {"folder": "a", "umask": 0o022,
         "env": {"USER": "ana", "LOGNAME": "ana", "USERNAME": "ana", "TZ": "GMT+12", "LC_ALL": "C", "PYTHONHASHSEED": "1"}}
SECOND = {"folder": "somewhere/much/deeper", "umask": 0o002,
          "env": {"USER": "ben", "LOGNAME": "ben", "USERNAME": "ben", "TZ": "GMT-14", "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": "2"}}


def build(home: Path, source: Path, output: str, command: list[str], how: dict) -> bytes:
    root = home / how["folder"]
    shutil.copytree(source, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    (root / output).unlink(missing_ok=True)
    before = os.umask(how["umask"])
    try:
        subprocess.run(command, cwd=root, env={**os.environ, **how["env"]}, check=True, stdout=subprocess.DEVNULL)
    finally:
        os.umask(before)
    made = root / output
    if os.name == "nt" and not made.exists():
        made = made.with_name(made.name + ".exe")        # compilers add the ending by themselves there
    return made.read_bytes()


def only_in(a: bytes, b: bytes, limit: int = 4) -> list[str]:
    """Readable text that is in one file and not in the other: usually enough to find the leak."""
    text = lambda x: dict.fromkeys(s.decode() for s in re.findall(rb"[ -~]{6,}", x))
    return [s for s in text(a) if s not in text(b)][:limit]


if __name__ == "__main__":
    cut = sys.argv.index("--")
    source, output, command = Path(sys.argv[1]), sys.argv[2], sys.argv[cut + 1:]
    with tempfile.TemporaryDirectory() as t:
        a = build(Path(t), source, output, command, FIRST)
        time.sleep(2.1)                                  # zip files count in steps of two seconds
        b = build(Path(t), source, output, command, SECOND)
        if a == b:
            print(f"same: {output} {hashlib.sha256(a).hexdigest()[:16]}")
            sys.exit(0)
        print(f"different: {output} has {len(a)} bytes, then {len(b)}")
        for name, x, y in (("first", a, b), ("second", b, a)):
            for s in only_in(x, y):
                print(f"  only in the {name}: {s.replace(t, '...')[:70]}")
        sys.exit(1)
