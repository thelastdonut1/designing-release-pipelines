"""Try to get a picture into libwebp by two ways, with Larkspur's own Windows packages. Needs Windows, and archive/.

    python make_old_release.py
    python two_doors.py

holiday.png is a PNG file. renamed.png is a WebP file with another name. scan.png is a TIFF file that holds WebP data, renamed
too. Each package is checked against its hash and unpacked, and then its own program opens the three with its own Pillow.
A package runs only with the Python it was made for: 1.8.0 with 3.9, 2.0.0 with 3.10, all the others with 3.11.
(two_doors_linux.py is the older test. It put a foreign TIFF library into Pillow's Linux package.)
"""
import hashlib, os, subprocess, sys, tempfile, zipfile
from pathlib import Path

ARCHIVE = Path(__file__).parent / "archive"
READERS = ["WebPImagePlugin.py", "TiffImagePlugin.py"]
ROWS = [                                     # what we call it, the package, files to delete after unpacking
    ("1.8.0", "1.8.0", []), ("1.8.0, both readers deleted", "1.8.0", READERS),
    ("2.0.0", "2.0.0", []), ("2.0.0, both readers deleted", "2.0.0", READERS),
    ("2.2.0", "2.2.0", []), ("2.2.1-rc1, without _webp", "2.2.1-rc1", []),
    ("2.2.0, both readers deleted", "2.2.0", READERS), ("2.2.1, formats=['PNG']", "2.2.1", []),
    ("2.4.0", "2.4.0", []), ("2.4.1", "2.4.1", []), ("2.4.2", "2.4.2", []),
]
PICTURES = ["holiday.png", "renamed.png", "scan.png"]
MAKE = """
import sys; sys.path.insert(0, sys.argv[1]); from PIL import Image
picture = Image.new("RGB", (64, 48), "tomato")
picture.save("holiday.png", "PNG")
picture.save("renamed.png", "WEBP", lossless=True)
picture.save("scan.png", "TIFF", compression="webp")
"""


def run(*args, cwd: Path) -> list[str]:
    done = subprocess.run([sys.executable, "-W", "ignore", *map(str, args)], cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(done.stderr)
    return done.stdout.splitlines()


def unpack(version: str, folder: Path) -> Path:
    package = ARCHIVE / f"larkspur-{version}-win-x64.zip"
    sums = dict(reversed(line.split("  ")) for line in (ARCHIVE / "SHA256SUMS").read_text().splitlines())
    if hashlib.sha256(package.read_bytes()).hexdigest() != sums[package.name]:
        raise SystemExit(f"{package.name} isn't the file on the list")
    with zipfile.ZipFile(package) as z:
        z.extractall(folder)
    return folder / "larkspur"


def fits(version: str) -> bool:
    tag = f".cp{sys.version_info.major}{sys.version_info.minor}-win_amd64.pyd"
    with zipfile.ZipFile(ARCHIVE / f"larkspur-{version}-win-x64.zip") as z:
        return any(name.endswith(tag) for name in z.namelist())


def shown(answer: str) -> str:
    """The format, if the picture came out in the right color, give or take."""
    kind, *color = answer.split()
    right = not color or all(abs(int(a) - b) < 9 for a, b in zip(color, (255, 99, 71)))
    return kind if right else "damaged"


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit(print("These are Windows packages. Nothing was tried."))
    rows = [r for r in ROWS if fits(r[1])]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        temp = Path(temp).resolve()
        (temp / "pictures").mkdir()
        run("-c", MAKE, unpack(rows[0][1], temp / "maker") / "lib", cwd=temp / "pictures")
        print(f"{'':30}{PICTURES[0]:13}{PICTURES[1]:13}{PICTURES[2]}")
        for number, (label, version, delete) in enumerate(rows):
            home = unpack(version, temp / str(number))
            for name in delete:
                (home / "lib" / "PIL" / name).unlink()
            about, *answers = run(home / "larkspur.py", *PICTURES, cwd=temp / "pictures")
            if str(home) not in about:
                raise SystemExit(f"not the package's own Pillow: {about}")
            print(f"{label:30}" + "".join(f"{shown(a):13}" for a in answers).rstrip())
