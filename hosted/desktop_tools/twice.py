"""The same installer built twice from the same files: the same bytes?   python twice.py inno|nsis"""
import hashlib, importlib, os, shutil, sys, time
from larkspur import LAB, build

LAB.mkdir(exist_ok=True)
tool = importlib.import_module(sys.argv[1])


def differ(a: bytes, b: bytes) -> str:
    if a == b:
        return f"the same {len(a):,} bytes, {hashlib.sha256(a).hexdigest()[:16]}"
    places = [n for n, (x, y) in enumerate(zip(a, b)) if x != y]
    return f"different: sizes {len(a):,} and {len(b):,}, {len(places)} bytes differ, the first at {places[0]:#x}, the last at {places[-1]:#x}" if places else "different sizes"


files = build("2.4.1")
first = tool.setup("2.4.1", files).read_bytes()
time.sleep(3)
print("a few seconds later:            ", differ(first, tool.setup("2.4.1", files).read_bytes()))
copies = {}
for name, path in files.items():                               # what a fresh checkout and a new build do to the dates
    folder = LAB / "copies"
    folder.mkdir(exist_ok=True)
    copies[name] = folder / name
    shutil.copyfile(path, copies[name])
print("the same files with new dates:  ", differ(first, tool.setup("2.4.1", copies).read_bytes()))
for path in copies.values():
    os.utime(path, (1_700_000_000, 1_700_000_000))
third = tool.setup("2.4.1", copies).read_bytes()
for name, path in files.items():
    copies[name] = LAB / "copies" / f"again-{name}"
    shutil.copyfile(path, copies[name])
    os.utime(copies[name], (1_700_000_000, 1_700_000_000))
print("dates set to the commit's time: ", differ(third, tool.setup("2.4.1", copies).read_bytes()))
if tool.__name__ == "inno":
    a = tool.setup("2.4.1", files, flags="notimestamp").read_bytes()
    print("with the flag notimestamp:      ", differ(a, tool.setup("2.4.1", copies, flags="notimestamp").read_bytes()))
else:
    a = tool.setup("2.4.1", files, head="SetDateSave off").read_bytes()
    print("with SetDateSave off:           ", differ(a, tool.setup("2.4.1", copies, head="SetDateSave off").read_bytes()))
