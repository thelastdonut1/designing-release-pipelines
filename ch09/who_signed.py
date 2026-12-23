"""The same valid records, judged with and without asking who signed them.

    pip install sigstore
    curl -o data/att-5.0.3.json https://registry.npmjs.org/-/npm/v1/attestations/sigstore@5.0.3
    curl -o data/att-semver-7.8.6.json https://registry.npmjs.org/-/npm/v1/attestations/semver@7.8.6
"""
import json, logging
from pathlib import Path
from sigstore.errors import VerificationError
from sigstore.models import Bundle
from sigstore.verify import Verifier, policy

logging.disable(logging.WARNING)
GITHUB = "https://token.actions.githubusercontent.com"


def record(path: str) -> Bundle:
    return Bundle.from_json(json.dumps(json.loads(Path(path).read_bytes())["attestations"][1]["bundle"]))


records = {"sigstore 5.0.3": record("data/att-5.0.3.json"), "semver 7.8.6": record("data/att-semver-7.8.6.json")}
signers = {
    "anybody": None,
    "sigstore/sigstore-js": "https://github.com/sigstore/sigstore-js/.github/workflows/release.yml@refs/heads/main",
    "npm/node-semver": "https://github.com/npm/node-semver/.github/workflows/release-integration.yml@refs/heads/main",
}
verifier = Verifier.production(offline=True)                 # the trusted keys came with the library
print(f"{'record':16}{'expected signer':23}verdict")
for expected, identity in signers.items():
    rule = policy.Identity(identity=identity, issuer=GITHUB) if identity else policy.UnsafeNoOp()
    for name, bundle in records.items():
        try:
            verifier.verify_dsse(bundle, rule)
            verdict = "accepted"
        except VerificationError as reason:
            verdict = f"refused: {str(reason).split(' https')[0]}"
        print(f"{name:16}{expected:23}{verdict}")
