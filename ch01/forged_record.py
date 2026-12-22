"""Forge a record for a swapped package and put it through the same checks as the real one."""
import base64, datetime, hashlib, json

import verify_record as real                       # prints the checks for the real record first
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def name(common: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "sigstore.dev"),
                      x509.NameAttribute(NameOID.COMMON_NAME, common)])


swapped = b"not the real package"
statement = json.loads(real.payload)
statement["subject"][0]["digest"]["sha512"] = hashlib.sha512(swapped).hexdigest()
payload = json.dumps(statement).encode()

# Our own authority with Sigstore's name on it, and a certificate that claims the real workflow.
authority_key, key = ec.generate_private_key(ec.SECP384R1()), ec.generate_private_key(ec.SECP256R1())
workflow = real.signer.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
start = datetime.datetime(2024, 10, 14, 16, 13, 45, tzinfo=datetime.timezone.utc)
real.signer = (x509.CertificateBuilder()
               .subject_name(x509.Name([])).issuer_name(name("sigstore-intermediate"))
               .public_key(key.public_key()).serial_number(x509.random_serial_number())
               .not_valid_before(start).not_valid_after(start + datetime.timedelta(minutes=10))
               .add_extension(workflow, critical=True).sign(authority_key, hashes.SHA384()))

kind = real.envelope["payloadType"].encode()
message = b"DSSEv1 %d %s %d %s" % (len(kind), kind, len(payload), payload)
real.envelope["signatures"] = [{"sig": base64.b64encode(key.sign(message, ec.ECDSA(hashes.SHA256())))}]

print("--- forged record, swapped package")
print("file matches statement:", hashlib.sha512(swapped).hexdigest() == json.loads(payload)["subject"][0]["digest"]["sha512"])
print("statement signed      :", real.works(real.check_signature, payload))
print("issued by Sigstore    :", real.works(real.check_issuer))
