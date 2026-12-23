"""List what PyInstaller packed into a program, without running it. Needs only Python and works on any system.

    python inside_pyinstaller.py larkspur.exe             files, and Python packages with their versions where the code has one
    python inside_pyinstaller.py larkspur.exe webp        only the names that contain a word, modules included

The layout is described in PyInstaller's manual under "Inspecting Archives". Tried with programs that 6.22.3 had made.
Only for programs that you built yourself: marshal, which reads the list of modules, isn't safe with a file that wants to trick it.
"""
import marshal, re, struct, sys, zlib
from pathlib import Path

COOKIE = struct.Struct("!8sIIII64s")              # near the end: a mark, the archive's size, place and size of its table, Python's version
ROW = struct.Struct("!IIIIBc")                    # size of the row, then place, size, full size, compressed or not, and kind of the entry
TEXT = re.compile(rb"[zZ\xfa\xda](.)", re.DOTALL)    # a short text in compiled code: a letter, its length, and then the text
NUMBER = re.compile(rb"\d+(\.\d+)+((a|b|rc|\.post|\.dev|\+)[\w.]+)?")
PLACES = ("{}.__version__", "{}._version", "{}.__about__", "{}", "{}.version", "{}.package_data")       # where packages keep their number


def entries(data: bytes):
    """(kind, name, content) of everything in the archive that sits behind the program."""
    mark = data.rfind(b"MEI\014\013\012\013\016")
    if mark < 0:
        raise SystemExit("not made by PyInstaller")
    _, size, table, length, _, _ = COOKIE.unpack_from(data, mark)
    start = mark + COOKIE.size - size
    at, end = start + table, start + table + length
    while at < end:
        row, place, stored, _, packed, kind = ROW.unpack_from(data, at)
        name = data[at + ROW.size:at + row].rstrip(b"\0").decode()
        content = data[start + place:start + place + stored]
        yield kind.decode(), name, zlib.decompress(content) if packed else content
        at += row


def modules(pyz: bytes) -> dict:
    """The Python modules: {name: compiled code}. Their list is stored as Python's own marshal format."""
    table = struct.unpack_from("!i", pyz, 8)[0]
    return {name: zlib.decompress(pyz[place:place + size]) if size else b""
            for name, (_, place, size) in marshal.loads(pyz[table:])}


def version_of(package: str, code: dict) -> str:
    """The first text that looks like a version, in the places where packages usually keep theirs. A guess, but a good one."""
    for place in PLACES:
        compiled = code.get(place.format(package), b"")
        if b"version" in compiled:
            for found in TEXT.finditer(compiled):
                text = compiled[found.end():found.end() + found.group(1)[0]]
                if NUMBER.fullmatch(text):
                    return text.decode()
    return ""


if __name__ == "__main__":
    word, files, code = "".join(sys.argv[2:]).lower(), [], {}
    for kind, name, content in entries(Path(sys.argv[1]).read_bytes()):
        if kind == "z":
            code = modules(content)
        elif kind in "bx":                        # libraries with machine code, and data
            files.append(name)
    if word:
        print("\n".join([f"file    {n}" for n in files if word in n.lower()] + [f"module  {n}" for n in code if word in n.lower()]))
        raise SystemExit
    print(f"{len(files)} files, {len(code)} Python modules")
    for name in files:
        print("file    ", name)
    for package in sorted({n.split(".")[0] for n in code} - set(sys.stdlib_module_names)):
        print("package ", package, version_of(package, code))
