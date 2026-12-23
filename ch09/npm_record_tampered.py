"""Damage the record in one place at a time and see which check notices."""
import base64, copy, json
from npm_record import Record

roots = json.load(open("data/trusted_root.json", encoding="utf-8"))
genuine = json.load(open("data/att-3.0.0.json", encoding="utf-8"))["attestations"][1]["bundle"]
other = json.load(open("data/att-3.0.0.json", encoding="utf-8"))["attestations"][0]["bundle"]        # npm's own record
tarball = open("data/sigstore-3.0.0.tgz", "rb").read()
CHECKS = {"statement_signed": "statement's signature", "issued_by_sigstore": "certificate chain",
          "issuance_published": "promise to publish", "log_signed_time": "log's signature",
          "in_time": "certificate's dates", "entry_is_ours": "entry is about this signature",
          "in_the_log": "entry is in the log"}


def edit(bundle, change):
    bundle = copy.deepcopy(bundle)
    change(bundle)
    return bundle


def new_commit(b):
    payload = base64.b64decode(b["dsseEnvelope"]["payload"]).replace(b"3a57a741", b"deadbeef")
    b["dsseEnvelope"]["payload"] = base64.b64encode(payload).decode()


def later(b):
    entry = b["verificationMaterial"]["tlogEntries"][0]
    entry["integratedTime"] = str(int(entry["integratedTime"]) + 3600)


def other_entry(b):
    b["verificationMaterial"]["tlogEntries"] = other["verificationMaterial"]["tlogEntries"]


def new_kind(b):
    b["dsseEnvelope"]["payloadType"] = "application/json"


def proof(b):
    path = b["verificationMaterial"]["tlogEntries"][0]["inclusionProof"]["hashes"]
    path[0], path[1] = path[1], path[0]


cases = {"nothing": lambda b: None, "commit ID in the statement": new_commit, "type of the message": new_kind,
         "time in the log entry": later, "log entry from another record": other_entry, "order of the proof's hashes": proof}
changed = tarball[:500] + bytes([tarball[500] ^ 1]) + tarball[501:]
print("tarball fits:", Record(genuine, roots).about(tarball), " with one bit changed:", Record(genuine, roots).about(changed))
print(f"{'we changed':31}noticed by")
for label, change in cases.items():
    record, noticed = Record(edit(genuine, change), roots), []
    for check, words in CHECKS.items():
        try:
            passed = getattr(record, check)()
        except ValueError:                                   # the entry isn't even the right shape
            passed = False
        if not passed:
            noticed.append(words)
    print(f"{label:31}{', '.join(noticed) or 'every check passes'}")
