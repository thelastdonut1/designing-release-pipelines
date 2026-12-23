"""Three attacks by someone who can answer the updater's requests but holds no key.

Everything the attacker serves here was really signed by the publisher, at some time.
Needs the `cryptography` package for Ed25519 signatures.
"""
import hashlib, json
from datetime import datetime, timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PRIVATE = Ed25519PrivateKey.generate()               # stays with the publisher
PUBLIC = PRIVATE.public_key()                        # is built into every copy of Larkspur
DAY = timedelta(days=1)
MONDAY = datetime(2026, 3, 2, 9, 0)


class Refused(Exception):
    pass


def order(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


# ---- the publisher ------------------------------------------------------------------
def installer(version: str) -> bytes:
    return f"Larkspur {version}, the real installer".encode()


def signed_manifest(number: int, version: str, signed_on: datetime) -> tuple[bytes, bytes]:
    body = json.dumps({"number": number, "version": version,
                       "sha256": hashlib.sha256(installer(version)).hexdigest(),
                       "expires": (signed_on + 7 * DAY).isoformat()}).encode()
    return body, PRIVATE.sign(body)


# ---- the installed copy -------------------------------------------------------------
def check(state: dict, body: bytes, signature: bytes, now: datetime, *, counter=False, expiry=False) -> str:
    """Decide what to do with a manifest. Remembers what it saw in state["seen"]."""
    PUBLIC.verify(signature, body)                   # raises InvalidSignature for a forgery
    manifest = json.loads(body)
    number, expires = manifest["number"], datetime.fromisoformat(manifest["expires"])
    if counter and number < state.get("seen", 0):
        raise Refused(f"manifest {number} is older than {state['seen']}, seen before")
    if expiry and now > expires:
        raise Refused(f"this manifest expired on {expires:%Y-%m-%d}")
    state["seen"] = number
    if order(manifest["version"]) > order(state["runs"]):
        return f"install {manifest['version']}"
    return "up to date"


def attempt(label: str, *args, **checks) -> None:
    try:
        print(f"  {label:30} {check(*args, **checks)}")
    except Refused as why:
        print(f"  {label:30} REFUSED: {why}")


def relabel() -> None:
    """Only the installer is signed. The manifest around it is a plain note."""
    old = installer("2.3.0")                         # has a known hole
    signature = PRIVATE.sign(old)                    # made on the day 2.3.0 came out
    note = {"version": "9.9.9", "file": old}         # written by the attacker
    PUBLIC.verify(signature, note["file"])           # passes: the file is genuine
    if order(note["version"]) > order("2.4.0"):
        print(f"  installing {note['version']}, which is really: {note['file'].decode()}")


def rollback(**checks) -> None:
    """2.4.1 has a hole, 2.4.2 closes it. This copy runs 2.4.0 and has put the update off."""
    state = {"runs": "2.4.0"}
    attempt("Monday, manifest 42", state, *signed_manifest(42, "2.4.2", MONDAY), MONDAY, **checks)
    attempt("Tuesday, attacker sends 41", state, *signed_manifest(41, "2.4.1", MONDAY - 3 * DAY), MONDAY + DAY, **checks)


def freeze(**checks) -> None:
    """2.4.2 is out since Tuesday. The attacker keeps answering with Monday's manifest."""
    state, monday = {"runs": "2.4.1"}, signed_manifest(41, "2.4.1", MONDAY)
    for days in (0, 6, 8, 365):
        attempt(f"day {days}", state, *monday, MONDAY + days * DAY, **checks)


if __name__ == "__main__":
    print("relabel: the installer is signed, the manifest is not"); relabel()
    print("rollback, manifest signed"); rollback()
    print("rollback, manifest signed and counted"); rollback(counter=True)
    print("freeze, manifest signed and counted"); freeze(counter=True)
    print("freeze, manifest signed, counted and dated"); freeze(counter=True, expiry=True)
    print("the same, on a computer whose clock says 2020")
    state, monday = {"runs": "2.4.1"}, signed_manifest(41, "2.4.1", MONDAY)
    attempt("day 365, by the wrong clock", state, *monday, datetime(2020, 1, 1), counter=True, expiry=True)
