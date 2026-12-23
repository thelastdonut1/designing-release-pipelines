"""List the libraries that Windows programs ask for when they start. Standard library only, any OS.

    python imports.py program.exe                 one program
    python imports.py package.whl [part of name]  every program and library inside a zip file

A Windows program (a PE file) carries an import table: the names of the libraries that must be loaded before it
runs. Libraries that a program loads by name later, while it runs, are not in this table. Neither are delay-loaded
ones, which have a table of their own that this script doesn't read.
"""
import struct, sys, zipfile
from pathlib import Path


def imports(data: bytes) -> list:
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe:pe + 4] == b"PE\0\0", "not a Windows program"
    sections, optional = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    head = pe + 24
    wide = struct.unpack_from("<H", data, head)[0] == 0x20B              # 64-bit programs have a longer header
    table = struct.unpack_from("<I", data, head + (112 if wide else 96) + 8)[0]

    def place(address: int) -> int:
        """Where in the file is the byte that will sit at this address in memory?"""
        for n in range(sections):
            size, start, raw_size, raw = struct.unpack_from("<4I", data, head + optional + n * 40 + 8)
            if start <= address < start + max(size, raw_size):
                return address - start + raw
        raise ValueError("address outside every section")

    names, at = [], place(table) if table else None
    while at is not None:
        name = struct.unpack_from("<I", data, at + 12)[0]
        if not name:
            break
        begin = place(name)
        names.append(data[begin:data.index(b"\0", begin)].decode())
        at += 20
    return names


def programs(path: Path, part: str) -> dict:
    if not zipfile.is_zipfile(path):
        return {path.name: path.read_bytes()}
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist() if n.lower().endswith((".exe", ".dll", ".pyd")) and part in n}


if __name__ == "__main__":
    path = Path(sys.argv[1])
    files = programs(path, sys.argv[2] if sys.argv[2:] else "")
    beside = {Path(name).name.lower() for name in programs(path, "")}
    for name, data in files.items():
        print(Path(name).name + (f"   (in {path.name})" if zipfile.is_zipfile(path) else ""))
        asked = imports(data)
        parts = [n for n in asked if n.lower().startswith("api-ms-win-crt-")]
        for library in sorted({n.lower(): n for n in asked if n not in parts}.values(), key=str.lower):
            print(f"    {library}{'   (in the package)' if library.lower() in beside else ''}")
        if parts:
            print(f"    api-ms-win-crt-*   ({len(parts)} parts of the C runtime)")
