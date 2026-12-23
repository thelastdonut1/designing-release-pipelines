"""Profile-guided optimization: the compiler watches the program run, then compiles it again.

Same source, same compiler, same folder. Only the file used for the practice run differs.
"""
import hashlib, os, subprocess, sys, tempfile
from pathlib import Path

SOURCES = ["main.c", "actions.c", "commands.c", "squeeze.c"]


def trained(work: Path, practice: bytes) -> str:
    for old in work.glob("*.gcda"):
        old.unlink()
    (work / "practice.bin").write_bytes(practice)
    base = ["gcc", "-O2", '-DBUILT_BY="release"', *SOURCES]
    env = dict(os.environ, SOURCE_DATE_EPOCH="1700000000")
    run = lambda *c: subprocess.run(c, cwd=work, env=env, check=True, capture_output=True)
    run(*base, "-fprofile-generate", "-o", "larkspur")
    run(str(work / "larkspur"), "pack", "practice.bin")
    run(*base, "-fprofile-use", "-o", "larkspur")
    return hashlib.sha256((work / "larkspur").read_bytes()).hexdigest()[:12]


if __name__ == "__main__":
    here = Path(__file__).parent
    sys.path.insert(0, str(here / "larkspur"))
    import build
    import shutil
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / "larkspur"
        shutil.copytree(here / "larkspur", root)
        build.command_table(root, build.ALL_FIXES)
        print("practiced on zeros     ", trained(root / "src", bytes(300_000)))
        print("practiced on zeros     ", trained(root / "src", bytes(300_000)))
        print("practiced on mixed data", trained(root / "src", bytes(range(256)) * 1200))
