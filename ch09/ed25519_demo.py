"""The same promise from a production scheme. Needs: pip install cryptography"""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

installer = b"larkspur-2.4.1-setup.exe, the real one"

private = Ed25519PrivateKey.generate()
public = private.public_key()
signature = private.sign(installer)
public.verify(signature, installer)          # raises InvalidSignature if it doesn't fit

print("public key", len(public.public_bytes_raw()), "bytes, signature", len(signature), "bytes")
try:
    public.verify(signature, installer.replace(b"r", b"R", 1))
except InvalidSignature:
    print("one byte changed: InvalidSignature")
