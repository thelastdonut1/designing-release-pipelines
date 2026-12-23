"""Pack stand-ins for Larkspur's Windows releases, with the real Pillow inside.

    python make_old_release.py [folder with the wheels]        fetches five wheels from PyPI (13 MB) unless they are there

It writes archive/*.zip and archive/SHA256SUMS. The program is made up: one file, larkspur.py, with the function that opens a
picture. Pillow is the real Windows wheel, unpacked into lib/ the way a packager would do it, its license included. A zip has
the same bytes on every machine, so the parts lists and the statements can name its hash (make_releases.py, make_vex.py).
"""
import hashlib, subprocess, sys, tempfile, zipfile
from pathlib import Path

ARCHIVE = Path(__file__).parent / "archive"
BY_NAME = '''    if path.suffix.lower() != ".png":
        raise ValueError("Larkspur opens PNG files")
    return Image.open(path)
'''
BY_CONTENT = '''    return Image.open(path, formats=["PNG"])
'''
RELEASES = [                             # version, Pillow, its Python, how it opens a picture, what is left out
    ("1.8.0", "8.4.0", "39", BY_NAME, None),
    ("2.0.0", "9.1.1", "310", BY_NAME, None),
    ("2.2.0", "9.5.0", "311", BY_NAME, None),
    ("2.2.1-rc1", "9.5.0", "311", BY_NAME, "PIL/_webp"),       # the candidate that closed one door of two
    ("2.2.1", "9.5.0", "311", BY_CONTENT, None),
    ("2.4.0", "10.0.0", "311", BY_CONTENT, None),
    ("2.4.1", "10.0.0", "311", BY_CONTENT, None),
    ("2.4.2", "10.0.1", "311", BY_CONTENT, None),
]
PROGRAM = '''"""Larkspur {version}, a program made up for a book. This is the part that opens a picture."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from PIL import Image, __version__


def open_picture(path):
{body}

if __name__ == "__main__":
    print("larkspur {version}, Pillow", __version__, "from", Path(Image.__file__).parent)
    for name in sys.argv[1:]:
        try:
            picture = open_picture(Path(name))
            print(picture.format, *picture.convert("RGB").getpixel((9, 9)))
        except OSError:                  # Pillow's "cannot identify image file" is one of these
            print("refused")
'''


def wheel(folder: Path, pillow: str, python: str) -> Path:
    name = f"Pillow-{pillow}-cp{python}-cp{python}-win_amd64.whl"
    if not (folder / name).exists():
        subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--disable-pip-version-check", "--no-deps", "--only-binary", ":all:",
                        "--platform", "win_amd64", "--python-version", python, "--dest", str(folder), f"Pillow=={pillow}"], check=True)
    return folder / name


def pack(out: Path, files: dict) -> str:
    """A zip without compression, dates or anything else that differs between machines. Returns its hash."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for name, data in files.items():
            entry = zipfile.ZipInfo(name)
            entry.create_system, entry.external_attr = 3, 0o644 << 16       # Python writes other values on Windows
            z.writestr(entry, data)
    return hashlib.sha256(out.read_bytes()).hexdigest()


if __name__ == "__main__":
    ARCHIVE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        wheels, sums = Path(sys.argv[1] if len(sys.argv) > 1 else temp), []
        for version, pillow, python, body, without in RELEASES:
            files = {"larkspur/larkspur.py": PROGRAM.format(version=version, body=body)}
            with zipfile.ZipFile(wheel(wheels, pillow, python)) as w:
                for name in w.namelist():
                    if not (without and name.startswith(without)):
                        files[f"larkspur/lib/{name}"] = w.read(name)
            out = ARCHIVE / f"larkspur-{version}-win-x64.zip"
            sums.append(f"{pack(out, files)}  {out.name}")
            print(sums[-1])
    (ARCHIVE / "SHA256SUMS").write_text("\n".join(sums) + "\n", newline="\n")
