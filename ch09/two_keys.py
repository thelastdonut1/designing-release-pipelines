"""What installed copies do when your signing key is lost or stolen. Needs: pip install cryptography

A copy accepts an update if any key it knows has signed it. The update brings the list of keys to know from then on.
"""
import json
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def public(key: Ed25519PrivateKey) -> str:
    return key.public_key().public_bytes_raw().hex()


def make_update(version: str, keys_to_know: list, signed_with: Ed25519PrivateKey) -> dict:
    body = json.dumps({"version": version, "keys": [public(k) for k in keys_to_know]}).encode()
    return {"body": body, "signature": signed_with.sign(body)}


class Copy:
    def __init__(self, *keys):
        self.keys = [public(k) for k in keys]

    def offer(self, update: dict) -> str:
        for key in self.keys:
            try:
                Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(update["signature"], update["body"])
            except InvalidSignature:
                continue
            self.keys = json.loads(update["body"])["keys"]
            return "accepts"
        return "refuses"


one, two, three, thiefs_own = (Ed25519PrivateKey.generate() for _ in range(4))


def story(*events):
    copies = Copy(one), Copy(one, two)
    for label, update in events:
        print(f"{label:42}{copies[0].offer(update):19}{copies[1].offer(update)}")


print(f"{'':42}{'knows key 1':19}knows keys 1 and 2")
story(("nothing wrong: update signed with 1", make_update("2.4.1", [one, two], one)))
print("key 1 is lost")
story(("  our update, signed with 2", make_update("2.4.1", [two, three], two)))
print("key 1 is stolen")
story(("  our update, signed with 2", make_update("2.4.1", [two, three], two)),
      ("  then the thief's, signed with 1", make_update("9.9.9", [thiefs_own], one)))
print("key 1 is stolen, and the thief is faster")
story(("  the thief's update, signed with 1", make_update("9.9.9", [thiefs_own], one)),
      ("  then ours, signed with 2", make_update("2.4.1", [two, three], two)))
print("key 1 is replaced in good time")
story(("  2.4.1, signed with 1, adds key 2", make_update("2.4.1", [one, two], one)),
      ("  2.4.2, signed with 2", make_update("2.4.2", [two, three], two)))
