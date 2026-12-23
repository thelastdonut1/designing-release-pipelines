"""A crash address only makes sense next to the debug information from the same build.

Linux with gcc, clang and binutils. Builds a release, splits off its debug information and strips the
program. Then it rebuilds the same source twice, with another compiler and with the first one again.
"""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "larkspur"))
import build as larkspur                                                   # noqa: E402


def out(*cmd) -> str:
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True).stdout


def build_id(path: Path) -> str:
    return re.search(r"Build ID: (\w+)", out("readelf", "-n", path)).group(1)[:12]


def release(folder: Path, cc: str) -> tuple[Path, Path, int]:
    """Returns the program customers get, the debug file that belongs to it, and the size before stripping."""
    shutil.copytree(HERE / "larkspur", folder, ignore=shutil.ignore_patterns("__pycache__", "larkspur"))
    exe = larkspur.build(folder, larkspur.ALL_FIXES, cc, ("-O2", "-g", "-Wl,--build-id"))
    size, debug = exe.stat().st_size, folder / "larkspur.debug"
    out("objcopy", "--only-keep-debug", exe, debug)
    out("strip", exe)
    return exe, debug, size


def place(debug: Path, address: int) -> str:
    where, line = out("addr2line", "-f", "-s", "-e", debug, hex(address)).split("\n")[:2]
    return f"{line.split(' ')[0]} in {where}()"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        shipped, kept, size = release(Path(t) / "shipped", "gcc")
        _, other, _ = release(Path(t) / "other", "clang")
        again, same, _ = release(Path(t) / "another folder", "gcc")
        start = int(re.search(r"^(\w+) \w cmd_pack$", out("nm", kept), re.M).group(1), 16)
        crash = start + 0x58
        print(f"crash report           build {build_id(shipped)}  address {crash:#x}")
        for label, debug in (("debug file we kept", kept), ("rebuilt with clang", other), ("rebuilt with gcc", same)):
            print(f"{label:<22} build {build_id(debug)}  {place(debug, crash)}")
        print(f"\nsame program from both gcc builds: {again.read_bytes() == shipped.read_bytes()}")
        print(f"{size:,} bytes with debug information, {shipped.stat().st_size:,} without")
