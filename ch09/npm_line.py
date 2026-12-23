"""npm signs one line of text per package version: name, version and hash. Check it by hand.

    pip install cryptography
    curl -o data/packument.json https://registry.npmjs.org/sigstore
    curl -o data/keys.json https://registry.npmjs.org/-/npm/v1/keys
"""
import base64, json
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

package = json.load(open("data/packument.json", encoding="utf-8"))
keys = {k["keyid"]: k for k in json.load(open("data/keys.json", encoding="utf-8"))["keys"]}
old, new = package["versions"]["3.0.0"]["dist"], package["versions"]["5.0.3"]["dist"]


def good(line: str, signature: dict) -> bool:
    key = serialization.load_der_public_key(base64.b64decode(keys[signature["keyid"]]["key"]))
    try:
        key.verify(base64.b64decode(signature["sig"]), line.encode(), ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


line = f"sigstore@3.0.0:{old['integrity']}"
print(line[:44] + "...")
print("as signed                    ", good(line, old["signatures"][0]))
print("same hash, called 5.0.3      ", good(line.replace("3.0.0", "5.0.3"), old["signatures"][0]))
print()
for version in ("3.0.0", "5.0.3"):
    signature = package["versions"][version]["dist"]["signatures"][0]
    key = keys[signature["keyid"]]
    print(version, "published", package["time"][version][:10], "key", key["keyid"][7:15],
          "expires", (key["expires"] or "never")[:10],
          good(f"sigstore@{version}:{package['versions'][version]['dist']['integrity']}", signature))
