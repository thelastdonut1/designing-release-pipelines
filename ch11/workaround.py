"""What does the advisory's workaround break? Delete Pillow's two readers from a copy and try.

    python workaround.py            (with Pillow 8.4.0, 9.1.1 or 9.5.0 installed)

PNG files still open with all three. JPEG files don't (with 9.5.0, those that carry EXIF
data), and asking any picture for its EXIF data fails.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

import PIL

SITE = Path(PIL.__file__).parents[1]
CODE = """
import io, sys; from PIL import Image, __version__
notes = Image.Exif(); notes[274] = 6
def attempt(name, action):
    try:
        action(); print(f"  {name:22} works")
    except Exception as problem:
        print(f"  {name:22} {type(problem).__name__}")
if sys.argv[2] == "make":
    picture = Image.new("RGB", (64, 48), "tomato")
    for kind in "PNG", "JPEG", "WEBP", "TIFF":
        picture.save(f"{sys.argv[1]}/a.{kind}", kind, exif=notes)
else:
    print("Pillow", __version__)
    for kind in "PNG", "JPEG", "WEBP", "TIFF":
        attempt("open a " + kind, lambda: Image.open(f"{sys.argv[1]}/a.{kind}").load())
    attempt("ask a PNG for EXIF", lambda: dict(Image.open(f"{sys.argv[1]}/a.PNG").getexif()))
"""

with tempfile.TemporaryDirectory() as temp:
    for step in "make", "try":
        for part in SITE.iterdir():                 # the Windows package has no Pillow.libs, later ones say pillow.libs
            if part.name == "PIL" or part.name.lower() == "pillow.libs":
                shutil.copytree(part, Path(temp, step, part.name))
        if step == "try":
            for reader in "WebPImagePlugin.py", "TiffImagePlugin.py":
                Path(temp, step, "PIL", reader).unlink()
        done = subprocess.run([sys.executable, "-W", "ignore", "-c", CODE, temp, step],
                              env={**os.environ, "PYTHONPATH": str(Path(temp, step))}, capture_output=True, text=True)
        print(done.stdout + done.stderr[-300:], end="")
