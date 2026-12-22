"""Check the signed origin record of the npm package sigstore 3.0.0. Needs: pip install sigstore"""
import base64, hashlib, json, urllib.request
from importlib.resources import files

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

NPM = "https://registry.npmjs.org"


def fetch(path: str) -> bytes:
    return urllib.request.urlopen(NPM + path).read()


def certificate(entry: dict) -> x509.Certificate:
    return x509.load_der_x509_certificate(base64.b64decode(entry["rawBytes"]))


def works(check, *args) -> bool:
    try:
        check(*args)
        return True
    except (InvalidSignature, ValueError):
        return False


package = fetch("/sigstore/-/sigstore-3.0.0.tgz")
record = json.loads(fetch("/-/npm/v1/attestations/sigstore@3.0.0"))["attestations"][1]["bundle"]
envelope = record["dsseEnvelope"]
payload = base64.b64decode(envelope["payload"])
signer = certificate(record["verificationMaterial"]["x509CertificateChain"]["certificates"][0])

# Sigstore's own certificates come with its Python package, not from the npm server.
trusted = files("sigstore") / "_store" / "https%3A%2F%2Ftuf-repo-cdn.sigstore.dev" / "trusted_root.json"
chain = json.loads(trusted.read_text())["certificateAuthorities"][-1]["certChain"]["certificates"]
intermediate, root = [certificate(entry) for entry in chain]


def check_signature(payload: bytes) -> None:
    kind = envelope["payloadType"].encode()
    message = b"DSSEv1 %d %s %d %s" % (len(kind), kind, len(payload), payload)
    signature = base64.b64decode(envelope["signatures"][0]["sig"])
    signer.public_key().verify(signature, message, ec.ECDSA(hashes.SHA256()))


def check_issuer() -> None:
    signer.verify_directly_issued_by(intermediate)
    intermediate.verify_directly_issued_by(root)


statement = json.loads(payload)
package_hash = hashlib.sha512(package).hexdigest()
print("file matches statement:", package_hash == statement["subject"][0]["digest"]["sha512"])
print("statement signed      :", works(check_signature, payload))
print("issued by Sigstore    :", works(check_issuer))
print("commit edited         :", works(check_signature, payload.replace(b"3a57a741", b"deadbeef")))
