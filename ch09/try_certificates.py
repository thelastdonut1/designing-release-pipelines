"""Expiry, theft, revocation and the wrong signer, all through one check() function."""
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tiny_certificates import certify, outcome, release

new_key = Ed25519PrivateKey.generate
authority, clock = new_key(), new_key()                       # every customer has both public keys beforehand
trust = {"authority": authority.public_key(), "clock": clock.public_key()}

ours = new_key()
certificate = certify(authority, "Larkspur", ours, "2026-03-01", "2026-03-31")
good, evil = b"larkspur-2.4.1-setup.exe", b"something nastier"

print("A homemade authority vouches for a homemade key")
fake_authority, theirs = new_key(), new_key()
forged = certify(fake_authority, "Larkspur", theirs, "2026-03-01", "2026-03-31")
print(outcome(evil, release(theirs, evil, forged), "2026-03-10", **trust))
print()

print("Certificate good for March 2026. Key stolen on 20 March.")
row = "{:9}{:13}{:11}{:13}{:9}{}"
print(row.format("signer", "signed", "timestamp", "checked", "revoked", "result"))
for signer, signed, stamped, checked, revoked in [
        ("us", "2026-03-10", False, "2026-03-12", False), ("us", "2026-03-10", False, "2028-03-12", False),
        ("us", "2026-03-10", True, "2028-03-12", False), ("thief", "2028-03-12", True, "2028-03-12", False),
        ("thief", "2026-03-22", True, "2026-03-25", False), ("thief", "2026-03-22", True, "2026-03-25", True),
        ("us", "2026-03-10", True, "2026-03-25", True), ("us", "2026-03-10", False, "2026-03-25", True)]:
    file = good if signer == "us" else evil                   # the thief has our key and our certificate
    made = release(ours, file, certificate, clock if stamped else None, signed)
    result = outcome(file, made, checked, revoked_from="2026-03-20" if revoked else None, **trust)
    print(row.format(signer, signed, "yes" if stamped else "no", checked, "yes" if revoked else "no", result))
print()

print("Another publisher, with a certificate of their own from the same authority")
stranger = new_key()
their_certificate = certify(authority, "another publisher", stranger, "2026-03-01", "2026-03-31")
print(outcome(evil, release(stranger, evil, their_certificate), "2026-03-12", **trust))
