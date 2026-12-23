"""Which changes does the Windows hash notice, and which does a plain SHA-256 notice?"""
import hashlib, sys
from authenticode import places_to_skip, remove_signature, windows_hash

exe = open(sys.argv[1], "rb").read()
checksum = places_to_skip(exe)[0][0]


def with_byte(data: bytes, offset: int) -> bytes:
    return data[:offset] + bytes([data[offset] ^ 1]) + data[offset + 1:]


versions = {
    "as published": exe,
    "signature removed": remove_signature(exe),
    "checksum field edited": with_byte(exe, checksum),
    "one byte of code edited": with_byte(exe, 1_000_000),
}
print(f"{'':25}{'Windows hash':20}SHA-256 of the file")
for label, data in versions.items():
    print(f"{label:25}{windows_hash(data)[:16]:20}{hashlib.sha256(data).hexdigest()[:16]}")
