"""The hash that a Windows signature covers, computed without Windows: python windows_hash.py program.exe ..."""
import hashlib, struct, sys
from pathlib import Path


def places_to_skip(exe: bytes) -> list[tuple[int, int]]:
    """The three places Windows leaves out of the hash, as (offset, length)."""
    header = struct.unpack_from("<I", exe, 0x3C)[0] + 24
    is_64_bit = struct.unpack_from("<H", exe, header)[0] == 0x20B
    checksum = header + 64
    pointer = header + (112 if is_64_bit else 96) + 4 * 8     # where the signature is
    offset, size = struct.unpack_from("<II", exe, pointer)
    return [(checksum, 4), (pointer, 8), (offset or len(exe), size)]


def windows_hash(exe: bytes) -> str:
    digest, position = hashlib.sha256(), 0
    for offset, length in places_to_skip(exe):
        digest.update(exe[position:offset])
        position = offset + length
    digest.update(exe[position:])
    return digest.hexdigest()


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(f"{Path(name).name:14} computed by us {windows_hash(Path(name).read_bytes())[:16]}")
