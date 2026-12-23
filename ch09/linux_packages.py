"""Does a Linux package carry its own signature? Look inside one .rpm and one .deb. Standard library only.

    python linux_packages.py gh_2.108.0_linux_amd64.rpm gh_2.108.0_linux_amd64.deb
"""
import struct, sys

rpm, deb = (open(name, "rb").read() for name in sys.argv[1:3])

# An .rpm starts with 96 bytes of lead, then a table of signatures and digests.
entries, _ = struct.unpack_from(">II", rpm, 96 + 8)
values = 96 + 16 + 16 * entries
for n in range(entries):
    tag, _, offset, count = struct.unpack_from(">IIII", rpm, 96 + 16 + 16 * n)
    if tag == 268:                                            # an OpenPGP signature over the package header
        signature = rpm[values + offset:values + offset + count]
        marker = signature.index(b"\x16\x21\x04")              # "signed by the key with this fingerprint"
        print(".rpm signature of", count, "bytes by key", signature[marker + 3:marker + 23].hex().upper())

# A .deb is an ar archive: 8 bytes, then members with 60-byte headers.
position, members = 8, []
while position < len(deb):
    name, size = deb[position:position + 16].decode().strip(), int(deb[position + 48:position + 58])
    members.append(name)
    position += 60 + size + size % 2
print(".deb members:", ", ".join(members))
