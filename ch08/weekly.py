"""The weekly signature, with a key of its own that can do nothing else.

The release key signs a manifest, once per release. The weekly key signs a note: this manifest is still the newest, and
until when. A copy wants both. weekly_job() is what the scheduled job runs, and the weekly key is the only one it holds.
Which manifest is the newest is something the job has to know from you. Our first version believed the server.
Needs the `cryptography` package for Ed25519 signatures.
"""
import hashlib, json
from datetime import datetime, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

RELEASE, WEEKLY = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()      # a person has one, the job the other
RELEASE_PUBLIC, WEEKLY_PUBLIC = RELEASE.public_key(), WEEKLY.public_key()         # both are built into every copy
MONDAY, DAY = datetime(2026, 3, 2, 6, 17), timedelta(days=1)


class Refused(Exception):
    pass


# ---- the publisher ------------------------------------------------------------------
def release(number: int, version: str, key=RELEASE) -> tuple[bytes, bytes]:
    body = json.dumps({"number": number, "version": version}).encode()             # no date in it
    return body, key.sign(body)


def vouch(body: bytes, today: datetime) -> tuple[bytes, bytes]:
    until = (today + 14 * DAY).isoformat()
    note = json.dumps({"newest": hashlib.sha256(body).hexdigest(), "until": until}).encode()
    return note, WEEKLY.sign(note)


def weekly_job(body: bytes, signature: bytes, ours: int, today: datetime) -> tuple[bytes, bytes]:
    """Every Monday: fetch the public manifest, check it, and vouch for it for two weeks."""
    RELEASE_PUBLIC.verify(signature, body)
    shown = json.loads(body)["number"]
    if shown != ours:                                    # `ours` doesn't come from the server
        raise Refused(f"the server shows manifest {shown}, our newest is {ours}")
    return vouch(body, today)


# ---- the installed copy -------------------------------------------------------------
def check(state: dict, manifest: tuple[bytes, bytes], note: tuple[bytes, bytes], now: datetime) -> str:
    (body, signature), (words, vouched) = manifest, note
    RELEASE_PUBLIC.verify(signature, body)               # what may be installed
    WEEKLY_PUBLIC.verify(vouched, words)                 # that it is still the newest
    fields, promise = json.loads(body), json.loads(words)
    if promise["newest"] != hashlib.sha256(body).hexdigest():
        raise Refused("the note is about another manifest")
    if now > datetime.fromisoformat(promise["until"]):
        raise Refused(f"the last note ran out on {promise['until'][:10]}")
    if fields["number"] < state["seen"]:
        raise Refused(f"manifest {fields['number']} is older than {state['seen']}")
    state["seen"] = fields["number"]
    return "up to date" if fields["version"] == state["runs"] else f"installs {fields['version']}"


def report(what: str, *offered) -> None:
    try:
        said = check({"runs": "2.4.3", "seen": 43}, *offered)
    except InvalidSignature:
        said = "REFUSED: bad signature"
    except Refused as why:
        said = f"REFUSED: {why}"
    print(f"{what:44}{said}")


if __name__ == "__main__":
    old, current, new = release(42, "2.4.2"), release(43, "2.4.3"), release(44, "2.5.0")
    report("a quiet week, the job has run", current, weekly_job(*current, 43, MONDAY), MONDAY + DAY)
    report("a release", new, weekly_job(*new, 44, MONDAY), MONDAY + DAY)
    report("the job has stopped, three weeks later", new, weekly_job(*new, 44, MONDAY), MONDAY + 21 * DAY)
    print("somebody has the weekly key")
    report("  their own release", release(45, "6.6.6", key=WEEKLY), (b"{}", WEEKLY.sign(b"{}")), MONDAY + DAY)
    report("  an old manifest, vouched for again", old, vouch(old[0], MONDAY), MONDAY + DAY)
    report("  today's manifest, week after week", current, vouch(current[0], MONDAY + 350 * DAY), MONDAY + 351 * DAY)
    print("somebody has the server and no key, and shows the job manifest 43 after 44 is out")
    a_year_later = MONDAY + 364 * DAY
    report("  the first job, a year later", current, vouch(current[0], a_year_later), a_year_later + DAY)
    try:
        weekly_job(*current, 44, a_year_later)
    except Refused as why:
        print(f"{'  the job now':44}STOPS: {why}")
