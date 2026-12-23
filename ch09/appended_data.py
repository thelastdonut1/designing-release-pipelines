"""Is the data after a program's last section part of the Windows hash? Many installers keep their payload there.

    pip install cryptography asn1crypto
    python appended_data.py installer.exe        # we used npp.8.7.Installer.x64.exe from Notepad++'s release page

Microsoft's page on the file format says that such data isn't hashed. This compares both readings with a real signature.
"""
import hashlib, struct, sys
from authenticode import content_of, places_to_skip, signature_block, windows_hash

exe = open(sys.argv[1], "rb").read()
header = struct.unpack_from("<I", exe, 0x3C)[0]
sections, optional = struct.unpack_from("<H", exe, header + 6)[0], struct.unpack_from("<H", exe, header + 20)[0]
ends = [sum(struct.unpack_from("<II", exe, header + 24 + optional + 40 * n + 16)) for n in range(sections)]
checksum, pointer, (signature, _) = places_to_skip(exe)

without, position = hashlib.sha256(), 0
for offset, length in (checksum, pointer):
    without.update(exe[position:offset])
    position = offset + length
without.update(exe[position:max(ends)])

inside = content_of(signature_block(exe))[-32:].hex()
print(f"after the last section     {signature - max(ends):,} bytes")
print("hash inside the signature ", inside[:32] + "...")
print("hashed with that data     ", windows_hash(exe)[:32] + "...", windows_hash(exe) == inside)
print("hashed without it         ", without.hexdigest()[:32] + "...", without.hexdigest() == inside)
