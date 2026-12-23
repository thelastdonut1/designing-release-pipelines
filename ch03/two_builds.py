"""One commit, two people, a second apart: build it twice, fix one cause at a time, compare.

Needs gcc (or clang: --cc clang). Works anywhere those do.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).parent
ALL = ("order", "time", "user", "path")
PROGRAM = "larkspur.exe" if os.name == "nt" else "larkspur"      # gcc adds the ending by itself


def differing(a: bytes, b: bytes) -> list[int]:
    return [i for i, (x, y) in enumerate(zip(a, b)) if x != y]


def build_as(who: str, home: Path, fixes, cc: str, change=None) -> bytes:
    """Copy the source to this person's folder and build it there, as them, in a fresh process."""
    root = home / who / "larkspur"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(HERE / "larkspur", root, ignore=shutil.ignore_patterns("__pycache__", "larkspur"))
    if change:
        change(root)
    env = dict(os.environ, LOGNAME=who, USER=who, USERNAME=who)
    env.pop("PYTHONHASHSEED", None)
    code = (f"import sys; sys.path.insert(0, {str(root)!r}); from pathlib import Path; import build;"
            f"build.build(Path({str(root)!r}), {tuple(fixes)!r}, {cc!r})")
    subprocess.run([sys.executable, "-B", "-c", code], check=True, env=env)
    return (root / PROGRAM).read_bytes()


def next_second():
    time.sleep(1.05 - time.time() % 1)


def pair(home: Path, fixes, cc: str, change=None):
    a = build_as("ana", home, fixes, cc)
    next_second()
    return a, build_as("ben", home, fixes, cc, change)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", default="gcc")
    ap.add_argument("--json")
    ap.add_argument("--show", action="store_true", help="build it as written and show what the program gives away")
    o = ap.parse_args()
    rows = []
    if o.show:
        with tempfile.TemporaryDirectory() as t:
            build_as("ana", Path(t), (), o.cc)
            for word in ("--version", "pakc"):
                r = subprocess.run([Path(t) / "ana" / "larkspur" / PROGRAM, word], capture_output=True, text=True)
                print(f"$ larkspur {word}\n{(r.stdout + r.stderr).replace(t, '...')}")
        sys.exit()
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        for n in range(len(ALL) + 1):
            a, b = pair(home, ALL[:n], o.cc)
            d = differing(a, b)
            if n == 0:
                for who, x in (("ana", a), ("ben", b)):
                    print(f"{who}   {len(x)} bytes   sha256 {sha(x)[:12]}")
                print(f"{len(d)} bytes differ\n")
            what = "as written" if n == 0 else "+ " + ALL[n - 1].replace("path", "folder")
            print(f"{what:<12}{len(d):>5} of {len(a)} bytes differ   ana {sha(a)[:12]}   ben {sha(b)[:12]}")
            rows.append({"step": what, "size": [len(a), len(b)], "differ": d, "sha": [sha(a), sha(b)]})
    if o.json:
        Path(o.json).write_text(json.dumps(rows))
