"""Open one npm provenance record and check every layer by hand.

    pip install cryptography
    curl -o data/att-3.0.0.json https://registry.npmjs.org/-/npm/v1/attestations/sigstore@3.0.0
    curl -o data/sigstore-3.0.0.tgz https://registry.npmjs.org/sigstore/-/sigstore-3.0.0.tgz
    copy trusted_root.json out of the sigstore Python package into data/

Teaching code. For real checks use a maintained library.
"""
import base64, hashlib, json
from datetime import datetime, timezone
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

unpack = base64.b64decode


def fits(key, signature: bytes, data: bytes) -> bool:
    try:
        key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def dsse_message(kind: str, payload: bytes) -> bytes:
    """What an envelope's signature covers: the type and the payload, each with its length."""
    return b"DSSEv1 %d %s %d %s" % (len(kind), kind.encode(), len(payload), payload)


def tree_hash(kind: int, data: bytes) -> bytes:
    return hashlib.sha256(bytes([kind]) + data).digest()


def climb(entry: bytes, index: int, size: int, path: list[bytes]) -> bytes:
    """Recompute the top hash of a log of `size` entries from one entry and its neighbours."""
    node, last = tree_hash(0, entry), size - 1
    for neighbour in path:
        if index % 2 or index == last:
            node = tree_hash(1, neighbour + node)
            while index % 2 == 0 and index:
                index, last = index // 2, last // 2
        else:
            node = tree_hash(1, node + neighbour)
        index, last = index // 2, last // 2
    assert last == 0
    return node


class Record:
    def __init__(self, bundle: dict, roots: dict):
        self.envelope = bundle["dsseEnvelope"]
        self.payload = unpack(self.envelope["payload"])
        self.signature = unpack(self.envelope["signatures"][0]["sig"])
        material = bundle["verificationMaterial"]
        holder = material.get("certificate") or material["x509CertificateChain"]["certificates"][0]
        self.certificate = x509.load_der_x509_certificate(unpack(holder["rawBytes"]))
        self.entry = material["tlogEntries"][0]
        self.body = unpack(self.entry["canonicalizedBody"])
        self.chains = [[x509.load_der_x509_certificate(unpack(c["rawBytes"])) for c in ca["certChain"]["certificates"]]
                       for ca in roots["certificateAuthorities"]]
        self.logs = {t["logId"]["keyId"]: serialization.load_der_public_key(unpack(t["publicKey"]["rawBytes"]))
                     for t in roots["tlogs"] + roots["ctlogs"]}

    def about(self, file: bytes) -> bool:
        subject = json.loads(self.payload)["subject"][0]
        return subject["digest"]["sha512"] == hashlib.sha512(file).hexdigest()

    def statement_signed(self) -> bool:
        message = dsse_message(self.envelope["payloadType"], self.payload)
        return fits(self.certificate.public_key(), self.signature, message)

    def issued_by_sigstore(self) -> bool:
        """Follow the chain up to a root. Everything above the certificate comes from our own list."""
        chain = next(c for c in self.chains if c[0].subject == self.certificate.issuer)
        self.parent, child = chain[0], self.certificate
        for issuer in chain + chain[-1:]:                    # the root signs itself
            child.verify_directly_issued_by(issuer)          # raises if the signature is wrong
            if not issuer.not_valid_before_utc <= self.logged_at() <= issuer.not_valid_after_utc:
                return False
            child = issuer
        return True

    def issuance_published(self) -> bool:
        """The certificate carries a promise, signed by a second log, that it was made public."""
        promise = self.certificate.extensions.get_extension_for_class(
            x509.PrecertificateSignedCertificateTimestamps).value[0]
        issuer = self.parent.public_key().public_bytes(serialization.Encoding.DER,
                                                       serialization.PublicFormat.SubjectPublicKeyInfo)
        body = self.certificate.tbs_precertificate_bytes
        when = int(promise.timestamp.replace(tzinfo=timezone.utc).timestamp() * 1000)
        when = when - when % 1000 + promise.timestamp.microsecond // 1000
        message = (b"\0\0" + when.to_bytes(8, "big") + b"\0\1" + hashlib.sha256(issuer).digest()
                   + len(body).to_bytes(3, "big") + body + b"\0\0")
        return fits(self.logs[base64.b64encode(promise.log_id).decode()], promise.signature, message)

    def logged_at(self) -> datetime:
        return datetime.fromtimestamp(int(self.entry["integratedTime"]), timezone.utc)

    def log_signed_time(self) -> bool:
        """The log signs its entry together with the time at which it accepted it."""
        receipt = {"body": self.entry["canonicalizedBody"], "integratedTime": int(self.entry["integratedTime"]),
                   "logID": unpack(self.entry["logId"]["keyId"]).hex(), "logIndex": int(self.entry["logIndex"])}
        message = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()
        promise = unpack(self.entry["inclusionPromise"]["signedEntryTimestamp"])
        return fits(self.logs[self.entry["logId"]["keyId"]], promise, message)

    def in_time(self) -> bool:
        return self.certificate.not_valid_before_utc <= self.logged_at() <= self.certificate.not_valid_after_utc

    def entry_is_ours(self) -> bool:
        """Without this, an attacker could show a real log entry about something else."""
        content = json.loads(self.body)["spec"]["content"]
        logged = content["envelope"]["signatures"][0]
        same_payload = content["payloadHash"]["value"] == hashlib.sha256(self.payload).hexdigest()
        same_signature = unpack(unpack(logged["sig"])) == self.signature
        same_certificate = x509.load_pem_x509_certificate(unpack(logged["publicKey"])) == self.certificate
        return same_payload and same_signature and same_certificate

    def in_the_log(self) -> bool:
        proof = self.entry["inclusionProof"]
        top = climb(self.body, int(proof["logIndex"]), int(proof["treeSize"]),
                    [unpack(p) for p in proof["hashes"]])
        note, signatures = proof["checkpoint"]["envelope"].split("\n\n")
        _, size, stated = note.split("\n")[:3]
        signature = unpack(signatures.split()[-1])[4:]
        return (top == unpack(stated) and size == proof["treeSize"]
                and fits(self.logs[self.entry["logId"]["keyId"]], signature, (note + "\n").encode()))

    def signer(self) -> tuple[str, str]:
        names = self.certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        issuer = self.certificate.extensions.get_extension_for_oid(
            x509.ObjectIdentifier("1.3.6.1.4.1.57264.1.1")).value.value.decode()
        return names.get_values_for_type(x509.UniformResourceIdentifier)[0], issuer


if __name__ == "__main__":
    roots = json.load(open("data/trusted_root.json", encoding="utf-8"))
    bundle = json.load(open("data/att-3.0.0.json", encoding="utf-8"))["attestations"][1]["bundle"]
    r = Record(bundle, roots)
    proof, moment = r.entry["inclusionProof"], "%Y-%m-%d %H:%M:%S"
    signer, vouched = (text.removeprefix("https://") for text in r.signer())
    print("statement names this file       ", r.about(open("data/sigstore-3.0.0.tgz", "rb").read()))
    print("statement signed with this key  ", r.statement_signed())
    print("key certified by Sigstore       ", r.issued_by_sigstore())
    print("promise to publish certificate  ", r.issuance_published())
    print("certificate valid               ", r.certificate.not_valid_before_utc.strftime(moment),
          "to", r.certificate.not_valid_after_utc.strftime("%H:%M:%S"))
    print("log entry made                  ", r.logged_at().strftime(moment) + ", signed by the log:", r.log_signed_time())
    print("entry is about this signature   ", r.entry_is_ours())
    print("entry is in the log             ", f"{r.in_the_log()}, {len(proof['hashes'])} hashes for "
          f"{int(proof['treeSize']):,} entries")
    print("signer:", signer)
    print("vouched for by:", vouched)
