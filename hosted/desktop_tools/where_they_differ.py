"""Which bytes of two Windows programs differ, and what those bytes are. Needs only Python.

    python where_they_differ.py one/larkspur.exe other/larkspur.exe
"""
import collections, struct, sys
from pathlib import Path


def fields(data: bytes) -> list:
    """(start, end, what it is) for the parts of a Windows program that builds like to change. Later entries are more exact."""
    if data[:2] != b"MZ":
        return [(0, len(data), "file")]
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count, optional_size = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    optional = pe + 24
    wide = struct.unpack_from("<H", data, optional)[0] == 0x20B
    folders = optional + (112 if wide else 96)
    headers = struct.unpack_from("<I", data, optional + 60)[0]
    found = [(0, headers, "other headers"), (pe + 8, pe + 12, "header: time"), (optional + 64, optional + 68, "header: checksum")]
    sections, end = [], headers
    for n in range(count):
        at = optional + optional_size + 40 * n
        name = data[at:at + 8].rstrip(b"\0").decode("latin-1")
        size, start, raw_size, raw = struct.unpack_from("<4I", data, at + 8)
        sections.append((start, max(size, raw_size), raw))
        found.append((raw, raw + raw_size, f"section {name}"))
        end = max(end, raw + raw_size)

    def place(address: int) -> int:
        return next((address - start + raw for start, size, raw in sections if start <= address < start + size), 0)

    def folder(n: int) -> tuple:
        address, size = struct.unpack_from("<II", data, folders + 8 * n)
        return (place(address), size) if address else (0, 0)

    debug, size = folder(6)
    for at in range(debug, debug + size, 28):
        kind, length, _, raw = struct.unpack_from("<4I", data, at + 12)
        found.append((at + 4, at + 8, "debug directory: time"))
        if kind == 2 and data[raw:raw + 4] == b"RSDS":
            found += [(raw + 4, raw + 20, "debug directory: ID of the .pdb"), (raw + 20, raw + 24, "debug directory: age of the .pdb"),
                      (raw + 24, raw + length, "debug directory: path of the .pdb")]
        elif length:
            found.append((raw, raw + length, {16: "debug directory: hash of the program", 19: "debug directory: hash of the .pdb"}.get(kind, f"debug directory: kind {kind}")))
    resources, size = folder(2)
    if size:
        found.append((resources + 4, resources + 8, "resources: time"))
    net, size = folder(14)
    if size:                                                   # a .NET program: the metadata has a heap of IDs
        root = place(struct.unpack_from("<I", data, net + 8)[0])
        at = root + 16 + struct.unpack_from("<I", data, root + 12)[0]
        streams = struct.unpack_from("<H", data, at + 2)[0]
        at += 4
        for _ in range(streams):
            start, length = struct.unpack_from("<II", data, at)
            name = data[at + 8:data.index(b"\0", at + 8)].decode()
            found.append((root + start, root + start + length, ".NET: ID of this build (MVID)" if name == "#GUID" else f".NET metadata {name}"))
            at += 8 + (len(name) + 4) // 4 * 4
    if end < len(data):
        found.append((end, len(data), "behind the program"))
        found += appended(data)
    return found


def appended(data: bytes) -> list:
    """The entries of the archive that PyInstaller puts behind the program."""
    mark = data.rfind(b"MEI\014\013\012\013\016")
    if mark < 0:
        return []
    _, size, table, length = struct.unpack_from("!8sIII", data, mark)
    start, found = mark + 88 - size, []
    at, end = start + table, start + table + length
    while at < end:
        row, place, stored = struct.unpack_from("!III", data, at)
        found.append((start + place, start + place + stored, "archive: " + data[at + 18:at + row].rstrip(b"\0").decode()))
        at += row
    return found


def differences(a: bytes, b: bytes) -> dict:
    """{what: number of bytes that differ}. If the sizes differ, everything after the first change usually does."""
    parts, count = fields(a), collections.Counter()
    for n, (x, y) in enumerate(zip(a, b)):
        if x != y:
            count[next(what for start, end, what in reversed(parts) if start <= n < end)] += 1
    if len(a) != len(b):
        count[f"size: {len(a):,} and {len(b):,}"] = abs(len(a) - len(b))
    return dict(count)


if __name__ == "__main__":
    one, other = (Path(name).read_bytes() for name in sys.argv[1:3])
    found = differences(one, other)
    print(f"{sum(found.values())} of {len(one):,} bytes differ")
    for what, number in found.items():
        print(f"{number:8}  {what}")
