"""Certificates, timestamps and revocation with nothing hidden. Needs: pip install cryptography

Real certificates use a binary format called X.509 and carry more fields. The logic is this.
"""
import hashlib, json
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


class Refused(Exception):
    pass


def signed(by: Ed25519PrivateKey, **claims) -> dict:
    body = json.dumps(claims, sort_keys=True).encode()
    return {"body": body, "signature": by.sign(body)}


def read(statement: dict, by: Ed25519PublicKey) -> dict:
    """Return the claims, but only if this key signed them."""
    try:
        by.verify(statement["signature"], statement["body"])
    except InvalidSignature:
        raise Refused("not signed by anyone we trust")
    return json.loads(statement["body"])


def fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(file, release, today, authority, clock, revoked_from=None) -> str:
    """Return the name of whoever signed the file, or refuse."""
    certificate = read(release["certificate"], authority)
    key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(certificate["key"]))
    try:
        key.verify(release["signature"], file)
    except InvalidSignature:
        raise Refused("signature doesn't fit the file")

    at = today                 # the date we judge the certificate by
    if "timestamp" in release:
        stamp = read(release["timestamp"], clock)
        if stamp["of"] != fingerprint(release["signature"]):
            raise Refused("timestamp is for some other signature")
        at = stamp["time"]

    if not certificate["start"] <= at <= certificate["end"]:
        raise Refused(f"not valid on {at}")
    if revoked_from and at >= revoked_from:
        raise Refused(f"revoked from {revoked_from}")
    return certificate["name"]


def certify(authority: Ed25519PrivateKey, name: str, key: Ed25519PrivateKey, start: str, end: str) -> dict:
    return signed(authority, name=name, key=key.public_key().public_bytes_raw().hex(), start=start, end=end)


def release(key: Ed25519PrivateKey, file: bytes, certificate: dict, clock=None, now=None) -> dict:
    made = {"certificate": certificate, "signature": key.sign(file)}
    if clock:                                                 # the clock writes the time, not the signer
        made["timestamp"] = signed(clock, of=fingerprint(made["signature"]), time=now)
    return made


def outcome(*args, **options) -> str:
    try:
        return "accepted, signed by " + check(*args, **options)
    except Refused as reason:
        return f"refused, {reason}"
