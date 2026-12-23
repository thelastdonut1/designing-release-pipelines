"""One complete check, and a list of servers that lie to it. Each case starts with a fresh copy.

The copy runs 2.4.3. It has seen manifest 43, and it refuses anything with a security number below 4.
Needs the `cryptography` package for Ed25519 signatures.
"""
import hashlib, itertools, json
from datetime import datetime, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

OURS, SOMEBODY = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
PUBLIC = OURS.public_key()                               # built into every copy of Larkspur
TODAY, DAY = datetime(2026, 3, 3, 9, 0), timedelta(days=1)
BUILT = datetime(2026, 2, 20)                            # when this copy was made, built in as well


class Refused(Exception):
    pass


# ---- the installed copy -------------------------------------------------------------
def check(state, body: bytes, signature: bytes, now: datetime, by_hand=False) -> dict:
    """Return the manifest, if this copy may act on it. `state` is the copy's memory."""
    PUBLIC.verify(signature, body)                       # raises InvalidSignature
    manifest = json.loads(body)
    if manifest["for"] != "larkspur stable":             # name the platform here too
        raise Refused(f"this is for {manifest['for']}")
    if manifest["security"] < state["floor"]:
        raise Refused(f"security {manifest['security']}, the floor is {state['floor']}")
    if not by_hand:                                      # a person may overrule these three
        if manifest["number"] < state["seen"]:
            raise Refused(f"manifest {manifest['number']} is older than {state['seen']}")
        if now < BUILT:                                  # earlier than the day this copy was made
            raise Refused(f"this computer's clock says {now:%Y-%m-%d}")
        if now > datetime.fromisoformat(manifest["expires"]):
            raise Refused(f"expired on {manifest['expires'][:10]}")
    state["seen"] = max(state["seen"], manifest["number"])
    return manifest


def take(name: str, pieces, limit: int) -> bytes:
    """Read what the server sends, but never more than was promised."""
    data = b""
    for piece in pieces:
        data += piece
        if len(data) > limit:
            raise Refused(f"{name} is longer than {limit} bytes")
    return data


def update(state: dict, server: dict, now: datetime, by_hand=False) -> str:
    body = take("the manifest", server["latest.json"], 16_384)
    manifest = check(state, body, take("the signature", server["latest.sig"], 64), now, by_hand)
    for name, promised in manifest["files"].items():
        if hashlib.sha256(take(name, server[name], promised["size"])).hexdigest() != promised["sha256"]:
            raise Refused(f"{name} is not the file in the manifest")
    return f"installs {manifest['version']}"


# ---- the publisher ------------------------------------------------------------------
def publish(number: int, version: str, plugin: str, security: int, signed_on: datetime,
            product="larkspur stable", key=OURS) -> dict:
    """Everything a web server would hold after this release. A file is a list of pieces."""
    files = {"larkspur.zip": f"Larkspur {version}".encode(), "plugin.zip": f"plug-in {plugin}".encode()}
    body = json.dumps({"for": product, "number": number, "version": version, "security": security,
                       "expires": (signed_on + 7 * DAY).isoformat(),
                       "files": {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                                 for name, data in files.items()}}).encode()
    return {"latest.json": [body], "latest.sig": [key.sign(body)], **{name: [data] for name, data in files.items()}}


old = publish(38, "2.3.0", "1.0", security=3, signed_on=TODAY - 90 * DAY)
last_week = publish(42, "2.4.2", "1.1", security=4, signed_on=TODAY - 6 * DAY)
today = publish(44, "2.5.0", "1.2", security=4, signed_on=TODAY)
beta = publish(97, "2.6.0-beta", "1.3", security=4, signed_on=TODAY, product="larkspur beta")

CASES = [
    ("today's release", today, TODAY, False),
    ("one byte of the program changed", {**today, "larkspur.zip": [b"Larkspur 2.5.X"]}, TODAY, False),
    ("a manifest signed with another key", publish(45, "6.6.6", "6.6", 4, TODAY, key=SOMEBODY), TODAY, False),
    ("2.3.0, sent as today's larkspur.zip", {**today, "larkspur.zip": old["larkspur.zip"]}, TODAY, False),
    ("today's program, an old plug-in", {**today, "plugin.zip": last_week["plugin.zip"]}, TODAY, False),
    ("the manifest of the beta channel", beta, TODAY, False),
    ("last week's manifest", last_week, TODAY, False),
    ("today's manifest, nine days later", today, TODAY + 9 * DAY, False),
    ("a file that never ends", {**today, "larkspur.zip": itertools.repeat(b"x" * 1024)}, TODAY, False),
    ("today's release on a stick, a month later", today, TODAY + 30 * DAY, True),
    ("2.3.0 on a stick, with its own manifest", old, TODAY, True),
    ("a release signed with our stolen key", publish(45, "6.6.6", "6.6", 4, TODAY), TODAY, False),
]

if __name__ == "__main__":
    for what, server, now, by_hand in CASES:
        try:
            said = update({"seen": 43, "floor": 4}, server, now, by_hand)
        except InvalidSignature:
            said = "REFUSED: bad signature"
        except Refused as why:
            said = f"REFUSED: {why}"
        print(f"{what:43}{said}")
