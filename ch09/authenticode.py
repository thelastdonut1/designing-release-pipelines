"""What a Windows signature covers, checked by hand on a real signed program.

    pip install cryptography asn1crypto
    python authenticode.py gh.exe          # gh.exe from gh_2.108.0_windows_amd64.zip

Teaching code: it checks the arithmetic of one file. Windows also checks purposes, policies and revocation.
"""
import hashlib, struct, sys
from asn1crypto import cms, parser, tsp
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding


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


def remove_signature(exe: bytes) -> bytes:
    (checksum, _), (pointer, _), (offset, _) = places_to_skip(exe)
    bare = bytearray(exe[:offset])
    bare[checksum:checksum + 4] = bytes(4)
    bare[pointer:pointer + 8] = bytes(8)
    return bytes(bare)


def signature_block(exe: bytes) -> cms.SignedData:
    offset, size = places_to_skip(exe)[2]
    length = struct.unpack_from("<I", exe, offset)[0]
    return cms.ContentInfo.load(exe[offset + 8:offset + length])["content"]


def certificates(signed: cms.SignedData) -> dict:
    found = [x509.load_der_x509_certificate(c.chosen.dump()) for c in signed["certificates"]]
    return {c.subject: c for c in found}


def signer_certificate(signed, signer):
    wanted = signer["sid"].chosen["serial_number"].native
    return next(c for c in certificates(signed).values() if c.serial_number == wanted)


def rsa_ok(certificate, signature: bytes, data: bytes) -> bool:
    try:
        certificate.public_key().verify(signature, data, padding.PKCS1v15(), hashes.SHA256())
        return True
    except InvalidSignature:
        return False


def content_of(signed: cms.SignedData) -> bytes:
    """What the signature is about: for a program, a small record holding the file's hash."""
    wrapped = parser.parse(signed["encap_content_info"]["content"].dump())[4]
    return parser.parse(wrapped)[4]


def signer_ok(signed: cms.SignedData) -> bool:
    """The signer signs a short list of attributes; one of them is the hash of the content."""
    signer = signed["signer_infos"][0]
    listed = next(a["values"][0].native for a in signer["signed_attrs"] if a["type"].native == "message_digest")
    to_sign = signer["signed_attrs"].untag().dump()
    return (listed == hashlib.sha256(content_of(signed)).digest()
            and rsa_ok(signer_certificate(signed, signer), signer["signature"].native, to_sign))


def chain(signed, certificate) -> list:
    """Follow issuer names upward, checking each signature, until a certificate signs itself."""
    links, known = [certificate], certificates(signed)
    while links[-1].issuer != links[-1].subject:
        parent = known.get(links[-1].issuer)
        if parent is None:
            break
        links[-1].verify_directly_issued_by(parent)
        links.append(parent)
    return links


def timestamp(signed: cms.SignedData):
    """The countersignature: a second signed message, whose content is the hash of the signature."""
    for attribute in signed["signer_infos"][0]["unsigned_attrs"]:
        if attribute["type"].dotted == "1.3.6.1.4.1.311.3.3.1":
            token = cms.ContentInfo.load(attribute["values"][0].dump())["content"]
            return token, tsp.TSTInfo.load(content_of(token))
    return None


def name(certificate) -> str:
    return certificate.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)[0].value


if __name__ == "__main__":
    exe = open(sys.argv[1], "rb").read()
    signed = signature_block(exe)
    print("left out of the hash      ", ", ".join(f"{n:,} at {o:,}" for o, n in places_to_skip(exe)))
    print("hash inside the signature ", content_of(signed)[-32:].hex()[:32] + "...")
    print("hash we compute           ", windows_hash(exe)[:32] + "...")
    print("signature over it is good ", signer_ok(signed))
    print()
    leaf = signer_certificate(signed, signed["signer_infos"][0])
    for c in chain(signed, leaf):
        print(f"{name(c):66}", c.not_valid_before_utc.date(), "to", c.not_valid_after_utc.date())
    print()
    token, info = timestamp(signed)
    signature = signed["signer_infos"][0]["signature"].native
    stamped = info["message_imprint"]["hashed_message"].native
    for label, when in (("certificate starts", leaf.not_valid_before_utc), ("timestamp", info["gen_time"].native),
                        ("certificate ends", leaf.not_valid_after_utc)):
        print(f"{label:26}", when.strftime("%Y-%m-%d %H:%M:%S UTC"))
    print("stamps this signature     ", stamped == hashlib.sha256(signature).digest())
    print("stamp is properly signed  ", signer_ok(token))
    stamp_chain, root = chain(token, signer_certificate(token, token["signer_infos"][0])), chain(signed, leaf)[-1]
    for c in stamp_chain:
        print(f"  {name(c):64}", c.not_valid_before_utc.date(), "to", c.not_valid_after_utc.date())
    stamp_chain[-1].verify_directly_issued_by(root)           # raises if the stamp doesn't lead to the same root
    print("  and that one is signed by", name(root))
