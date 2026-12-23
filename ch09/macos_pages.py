"""A macOS signature covers a list of page hashes. Recompute the list for a real program.

    pip install cryptography asn1crypto
    python macos_pages.py gh          # bin/gh from gh_2.108.0_macOS_arm64.zip
"""
import hashlib, struct, sys
from asn1crypto import cms
from cryptography import x509
from authenticode import rsa_ok, signer_certificate

LC_CODE_SIGNATURE, CODE_DIRECTORY, CMS_SIGNATURE = 0x1D, 0xFADE0C02, 0xFADE0B01


def signature_area(program: bytes) -> bytes:
    commands, position = struct.unpack_from("<I", program, 16)[0], 32
    for _ in range(commands):
        kind, size = struct.unpack_from("<II", program, position)
        if kind == LC_CODE_SIGNATURE:
            offset, length = struct.unpack_from("<II", program, position + 8)
            return program[offset:offset + length]
        position += size
    raise ValueError("not signed")


def parts(area: bytes) -> dict[int, bytes]:
    found = {}
    for n in range(struct.unpack_from(">I", area, 8)[0]):
        start = struct.unpack_from(">I", area, 12 + 8 * n + 4)[0]
        magic, length = struct.unpack_from(">II", area, start)
        found[magic] = area[start:start + length]
    return found


program = open(sys.argv[1], "rb").read()
found = parts(signature_area(program))
directory = found[CODE_DIRECTORY]
first_hash, _, _, pages, covered = struct.unpack_from(">IIIII", directory, 16)
page = 1 << directory[39]
good = sum(hashlib.sha256(program[n * page:min((n + 1) * page, covered)]).digest()
           == directory[first_hash + 32 * n:first_hash + 32 * (n + 1)] for n in range(pages))
print(f"pages of {page:,} bytes: {pages:,}, matching: {good:,}")

signed = cms.ContentInfo.load(found[CMS_SIGNATURE][8:])["content"]
signer = signed["signer_infos"][0]
listed = next(a["values"][0].native for a in signer["signed_attrs"] if a["type"].native == "message_digest")
leaf = signer_certificate(signed, signer)
fits = rsa_ok(leaf, signer["signature"].native, signer["signed_attrs"].untag().dump())
print("signature is over the list:", fits and listed == hashlib.sha256(directory).digest())
for certificate in signed["certificates"]:
    c = x509.load_der_x509_certificate(certificate.chosen.dump())
    if "Application" in c.subject.rfc4514_string():
        print(c.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)[0].value,
              c.not_valid_before_utc.date(), "to", c.not_valid_after_utc.date())
