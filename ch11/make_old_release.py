"""Pack a stand-in for an archived release, with the real Pillow inside.

The program is one made-up file. Pillow is the real Windows wheel from PyPI, unpacked
into lib/ the way a packager would do it. (The tiny zips in dist/ are something else:
they give the parts lists a hash that is the same on every machine.)
Usage: python make_old_release.py path/to/Pillow-8.4.0-cp39-cp39-win_amd64.whl [version [leave out]]
"""
import sys, zipfile
from pathlib import Path

version = sys.argv[2] if len(sys.argv) > 2 else "1.8.0"
out = Path(__file__).parent / f"archive/larkspur-{version}-win-x64.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z, zipfile.ZipFile(sys.argv[1]) as w:
    z.writestr("larkspur/larkspur.py", f"print('Larkspur {version}')\n")
    for name in w.namelist():
        if len(sys.argv) > 3 and name.startswith(sys.argv[3]):
            continue                          # the candidate for 2.2.1: PIL/_webp left out
        z.writestr(f"larkspur/lib/{name}", w.read(name))
print(out.name, out.stat().st_size, "bytes")
