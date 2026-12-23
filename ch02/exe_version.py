"""Read the version record inside a Windows program, on any operating system. Standard library only.

    python exe_version.py gh.exe

A Windows version resource holds the version twice: as four 16-bit numbers, which programs compare,
and as text, which people read. This prints both, so you can see whether they agree.
"""
import struct, sys
from pathlib import Path

RT_VERSION = 16                                   # resource type number for version information
SIGNATURE = struct.pack("<I", 0xFEEF04BD)         # marks the start of the numeric block


def version_resource(pe: bytes) -> bytes:
    """Walk the PE headers to the resource section and return the raw VS_VERSIONINFO bytes."""
    head = struct.unpack_from("<I", pe, 0x3C)[0]
    if pe[:2] != b"MZ" or pe[head:head + 4] != b"PE\0\0":
        raise ValueError("not a Windows program")
    sections, = struct.unpack_from("<H", pe, head + 6)
    optional_size, = struct.unpack_from("<H", pe, head + 20)
    optional = head + 24
    is_64bit = struct.unpack_from("<H", pe, optional)[0] == 0x20B
    directory = optional + (112 if is_64bit else 96) + 2 * 8        # third data directory: resources
    root, size = struct.unpack_from("<II", pe, directory)
    if not size:
        raise ValueError("no resources in this program")

    table = optional + optional_size
    for i in range(sections):
        virtual_size, virtual, raw_size, raw = struct.unpack_from("<IIII", pe, table + 40 * i + 8)
        if virtual <= root < virtual + max(virtual_size, raw_size):
            base = raw + root - virtual
            break
    else:
        raise ValueError("resource section not found")

    def entries(offset: int):
        named, numbered = struct.unpack_from("<HH", pe, base + offset + 12)
        for k in range(named + numbered):
            yield struct.unpack_from("<II", pe, base + offset + 16 + 8 * k)

    node = next((child for name, child in entries(0) if name == RT_VERSION), None)
    if node is None:
        raise ValueError("no version resource in this program")
    while node & 0x80000000:                      # descend: type, then name, then language
        node = next(entries(node & 0x7FFFFFFF))[1]
    address, length = struct.unpack_from("<II", pe, base + node)
    start = raw + address - virtual
    return pe[start:start + length]


def numbers(resource: bytes) -> tuple[str, str]:
    at = resource.index(SIGNATURE)
    file_hi, file_lo, product_hi, product_lo = struct.unpack_from("<IIII", resource, at + 8)
    return tuple(f"{hi >> 16}.{hi & 0xFFFF}.{lo >> 16}.{lo & 0xFFFF}"
                 for hi, lo in ((file_hi, file_lo), (product_hi, product_lo)))


def strings(resource: bytes) -> dict[str, str]:
    """The text table. Each entry: total length, value length, type, UTF-16 key, UTF-16 value."""
    found = {}
    for key in ("ProductName", "FileVersion", "ProductVersion", "Comments"):
        name = key.encode("utf-16-le") + b"\0\0"
        at = resource.find(name)
        while at != -1 and at % 2:
            at = resource.find(name, at + 1)
        if at == -1:
            continue
        chars, = struct.unpack_from("<H", resource, at - 4)
        value = (at + len(name) + 3) // 4 * 4
        found[key] = resource[value:value + 2 * chars].decode("utf-16-le").split("\0")[0]
    return found


if __name__ == "__main__":
    for path in sys.argv[1:]:
        info = version_resource(Path(path).read_bytes())
        file_number, product_number = numbers(info)
        print(Path(path).name)
        print(f"  numbers  file {file_number}, product {product_number}")
        for key, value in strings(info).items():
            print(f"  text     {key}: {value}")
