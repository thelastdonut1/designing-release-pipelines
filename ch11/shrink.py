"""One line of Larkspur 2.2, run with the old Pillow and with the fixed one."""
import warnings

from PIL import Image, __version__

warnings.simplefilter("ignore")
try:
    print(f"Pillow {__version__}:", Image.new("RGB", (64, 48)).resize((32, 24), Image.ANTIALIAS).size)
except AttributeError as problem:
    print(f"Pillow {__version__}: AttributeError: {problem}")
