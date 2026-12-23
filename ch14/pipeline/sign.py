"""Step 6, sign: a statement that only the holder of the private key could have made.

Takes in:       manifest.json, the private key, and the public key as it is in the commit.
Leaves behind:  manifest.json.sig, an Ed25519 signature over the manifest's exact bytes.
Run again:      the same key and the same bytes give the same signature.

One signature covers every file, because the manifest holds all their hashes.

Whoever copies the private key can sign as you for as long as customers trust its other
half. Here it is a file in work/, which Git ignores, and on Linux and macOS only your
account can read it. That is good enough for learning and not for shipping. A real pipeline
asks something else to sign and never holds the key: a hardware token, or a cloud signing
service. Or there is no lasting key at all, as in .github/workflows/release.yml, where the
identity of the workflow takes its place.
"""
import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization as pem
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from pipeline.common import Stop, git

PUBLIC, PRIVATE = "release-key.pub", "signing-key.pem"


def make_keys(repo: Path, work: Path) -> str:
    """Once per product. The public half is committed, and goes to every customer."""
    if (repo / PUBLIC).exists() or (work / PRIVATE).exists():
        raise Stop("there is a key already, and customers may trust it. Not replacing it")
    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(
        pem.Encoding.PEM, pem.PrivateFormat.PKCS8, pem.NoEncryption())
    public = key.public_key().public_bytes(
        pem.Encoding.PEM, pem.PublicFormat.SubjectPublicKeyInfo)
    work.mkdir(parents=True, exist_ok=True)
    only_me = os.open(work / PRIVATE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with open(only_me, "wb") as file:
        file.write(private)
    (repo / PUBLIC).write_bytes(public)
    return f"{work / PRIVATE} signs: keep it to yourself\n{PUBLIC} checks: commit it"


def open_signed(manifest: bytes, signature: bytes, public_key: bytes) -> dict:
    """The contents of a manifest, if the signature fits. Nothing is parsed before that."""
    try:
        pem.load_pem_public_key(public_key).verify(signature, manifest)
    except InvalidSignature:
        raise Stop("the manifest is not signed by the key that we trust") from None
    return json.loads(manifest)


def perform(run) -> str:
    if not (run.work / PRIVATE).exists():
        raise Stop("there is no key to sign with. `python -m pipeline keygen` makes one")
    key = pem.load_pem_private_key((run.work / PRIVATE).read_bytes(), password=None)
    manifest = run.read("manifest.json")
    signature = key.sign(manifest)
    trusted = git(run.repo, "cat-file", "blob", f"{run.commit}:{PUBLIC}")
    open_signed(manifest, signature, trusted)   # find out here, and not at a customer's
    run.write("manifest.json.sig", signature)
    return "manifest.json is signed, and the public key in the commit agrees"
