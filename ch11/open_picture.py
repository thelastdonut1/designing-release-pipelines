"""Does Larkspur ever hand a file to libwebp? Run the question instead of arguing it.

Needs Pillow 9.5.0 to 10.0.1. The two functions stand for Larkspur 2.2.0 and 2.4.1.
"""
import io, tempfile
from pathlib import Path

from PIL import Image, UnidentifiedImageError, WebPImagePlugin, __version__, features


def open_2_2(path):
    if path.suffix.lower() != ".png":
        raise ValueError("Larkspur opens PNG files")
    return Image.open(path)


def open_2_4(path):
    return Image.open(path, formats=["PNG"])


calls = []
for name in ("WebPAnimDecoder", "WebPDecode"):           # the two doors into libwebp
    real = getattr(WebPImagePlugin._webp, name)
    setattr(WebPImagePlugin._webp, name,
            lambda *a, real=real, name=name: calls.append(name) or real(*a))

folder = Path(tempfile.mkdtemp())
picture = Image.new("RGB", (64, 48), "tomato")
picture.save(folder / "holiday.png")
data = io.BytesIO()
picture.save(data, "WEBP", lossless=True)
(folder / "renamed.png").write_bytes(data.getvalue())    # WebP bytes, PNG name

print(f"Pillow {__version__}, libwebp {features.version_module('webp')}")
for version, opener in ("2.2.0", open_2_2), ("2.4.1", open_2_4):
    for file in "holiday.png", "renamed.png":
        calls.clear()
        try:
            result = "opened as " + opener(folder / file).format
        except UnidentifiedImageError:
            result = "refused"
        print(f"{version}  {file:12} {result:15} calls into libwebp: {len(calls)}")
