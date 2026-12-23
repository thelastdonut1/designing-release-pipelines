"""What a certificate says, read out of a real signed program.

    pip install cryptography asn1crypto
    python show_certificate.py gh.exe          # gh.exe from gh_2.108.0_windows_amd64.zip
"""
import sys
from cryptography import x509
from authenticode import certificates, name, signature_block, signer_certificate

signed = signature_block(open(sys.argv[1], "rb").read())
certificate = signer_certificate(signed, signed["signer_infos"][0])
fields = {field.oid: field.value for field in certificate.subject}
purposes = certificate.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
names = x509.NameOID
print("this public key ", type(certificate.public_key()).__name__[:3], certificate.public_key().key_size, "bits,",
      f"{certificate.public_key().public_numbers().n:x}"[:24] + "...")
print("belongs to      ", ", ".join(fields[o] for o in (names.ORGANIZATION_NAME, names.LOCALITY_NAME,
                                                       names.STATE_OR_PROVINCE_NAME, names.COUNTRY_NAME)))
print("may be used for ", "signing code" if x509.ExtendedKeyUsageOID.CODE_SIGNING in purposes else "something else")
print("from            ", f"{certificate.not_valid_before_utc:%Y-%m-%d %H:%M:%S} UTC")
print("to              ", f"{certificate.not_valid_after_utc:%Y-%m-%d %H:%M:%S} UTC")
issuer = certificates(signed)[certificate.issuer]
certificate.verify_directly_issued_by(issuer)                # raises if this authority didn't sign it
print("says            ", name(issuer), "(and its signature fits)")
