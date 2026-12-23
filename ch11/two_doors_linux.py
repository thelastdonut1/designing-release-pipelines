"""Two ways into libwebp: a WebP file, and a TIFF file that holds WebP data.

    python two_doors_linux.py path/to/a/TIFF/library/built/with/WebP/support

Needs Linux and Pillow 9.5.0. In Pillow's Windows package the TIFF library inside
PIL/_imaging was built with WebP support. In the Linux package it was not. To see here
what the Windows build does, name a TIFF library that has it, for example
/lib/x86_64-linux-gnu/libtiff.so.6 on Debian or Ubuntu. It takes the place of Pillow's own
in a temporary copy.
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path

import PIL

SITE = Path(PIL.__file__).parents[1]
WAYS = [                                     # what we call it, files to delete, formats
    ("2.2.0 as shipped", [], None),
    ("without _webp", ["_webp*"], None),
    ("without both readers", ["WebPImagePlugin.py", "TiffImagePlugin.py"], None),
    ("formats=['PNG']", [], ["PNG"]),
]
MAKE = """
import sys; from PIL import Image
picture = Image.new("RGB", (64, 48), "tomato")
picture.save(sys.argv[1] + "/holiday.png", "PNG")
picture.save(sys.argv[1] + "/renamed.png", "WEBP", lossless=True)
picture.save(sys.argv[1] + "/scan.png", "TIFF", compression="webp")
"""
TRY = """
import json, sys; from PIL import Image
for file in "holiday.png", "renamed.png", "scan.png":
    try:
        picture = Image.open(sys.argv[1] + "/" + file, formats=json.loads(sys.argv[2]))
        color = picture.convert("RGB").getpixel((9, 9))      # tomato, give or take
        ok = all(abs(a - b) < 9 for a, b in zip(color, (255, 99, 71)))
        print(picture.format if ok else "damaged")
    except OSError:                          # Pillow's "cannot identify" is one of these
        print("refused")
"""


def run(site, code, *args):
    done = subprocess.run([sys.executable, "-W", "ignore", "-c", code, *map(str, args)],
                          env={"PYTHONPATH": str(site)}, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(done.stderr)
    return done.stdout.split()


def copy_of_pillow(folder, delete=()):
    shutil.copytree(SITE / "PIL", folder / "PIL", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(SITE / "Pillow.libs", folder / "Pillow.libs")
    ours, = (folder / "Pillow.libs").glob("libtiff*")
    shutil.copy(sys.argv[1], ours)
    for pattern in delete:
        for file in (folder / "PIL").glob(pattern):
            file.unlink()
    return folder


with tempfile.TemporaryDirectory() as temp:
    pictures = Path(temp) / "pictures"
    pictures.mkdir()
    run(copy_of_pillow(Path(temp) / "whole"), MAKE, pictures)
    print(f"{'':22}{'holiday.png':13}{'renamed.png':13}scan.png")
    for number, (label, delete, formats) in enumerate(WAYS):
        site = copy_of_pillow(Path(temp) / str(number), delete)
        got = run(site, TRY, pictures, json.dumps(formats))
        print(f"{label:22}{got[0]:13}{got[1]:13}{got[2]}")
