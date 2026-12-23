"""Look inside release files without installing them. Standard library only, works on any system.

contents(path) yields (name, bytes) for every file inside a zip, tar, .deb or .rpm. For anything else it raises
ValueError, because "nothing inside" and "couldn't look" are different answers. It is written for reading your own
release files, not for hostile input.
"""
import gzip, io, struct, tarfile, zipfile
from collections.abc import Iterator
from pathlib import Path


def contents(path: Path) -> Iterator[tuple[str, bytes]]:
    data = path.read_bytes()
    if data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for entry in z.infolist():
                if not entry.is_dir():
                    yield entry.filename, z.read(entry)
    elif data[:8] == b"!<arch>\n":
        yield from deb(data)
    elif data[:4] == b"\xed\xab\xee\xdb":
        yield from rpm(data)
    elif path.name.endswith((".tar", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2")):
        yield from tar(data)
    else:
        raise ValueError(f"don't know how to open {path.name}")


def tar(data: bytes) -> Iterator[tuple[str, bytes]]:
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for entry in t:
            if entry.isfile():
                yield entry.name, t.extractfile(entry).read()


def deb(data: bytes) -> Iterator[tuple[str, bytes]]:
    """A .deb is an old Unix "ar" archive. The files to install are in its member data.tar.*"""
    at = 8
    while at < len(data):
        name = data[at:at + 16].decode().strip().rstrip("/")
        size = int(data[at + 48:at + 58])
        if name.startswith("data.tar"):
            yield from tar(data[at + 60:at + 60 + size])
        at += 60 + size + size % 2


def rpm(data: bytes) -> Iterator[tuple[str, bytes]]:
    """A 96-byte lead, a signature header, a main header, then a compressed "cpio" archive."""
    def end_of_header(at: int) -> int:
        entries, size = struct.unpack_from(">II", data, at + 8)
        return at + 16 + 16 * entries + size

    signature_end = end_of_header(96)
    payload = data[end_of_header((signature_end + 7) // 8 * 8):]
    if payload[:2] != b"\x1f\x8b":
        raise ValueError("only gzip payloads are handled here")
    cpio, at = gzip.decompress(payload), 0
    while True:
        field = [int(cpio[at + 6 + 8 * k:at + 14 + 8 * k], 16) for k in range(13)]
        mode, size, name_size = field[1], field[6], field[11]
        name = cpio[at + 110:at + 109 + name_size].decode()
        if name == "TRAILER!!!":
            return
        start = (at + 110 + name_size + 3) // 4 * 4
        if mode & 0o170000 == 0o100000:                    # a regular file
            yield name, cpio[start:start + size]
        at = (start + size + 3) // 4 * 4
