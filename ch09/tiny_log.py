"""A public log in miniature: what an outsider can prove, and what they can notice. Standard library only."""
import hashlib


def top(entries: list[bytes]) -> bytes:
    """The hash at the top of the tree, built as RFC 9162 describes."""
    if len(entries) == 1:
        return hashlib.sha256(b"\0" + entries[0]).digest()
    half = 1
    while half * 2 < len(entries):
        half *= 2
    return hashlib.sha256(b"\1" + top(entries[:half]) + top(entries[half:])).digest()


OURS = b"larkspur/larkspur release.yml"
log = [OURS + b" 2.4.%d" % (n // 400) if n % 400 == 0 else b"somebody else, entry %d" % n for n in range(1000)]
kept = top(log)                                               # an outsider writes this down
print("1,000 entries, top hash            ", kept.hex()[:12])

log += [b"somebody else, entry %d" % n for n in range(1000, 1499)] + [OURS + b" 2.4.9"]
print("grown to 1,500, first 1,000 as kept", top(log[:1000]) == kept)

rewritten = log[:]
rewritten[400] = b"nothing to see here"
print("same, with one old entry rewritten ", top(rewritten[:1000]) == kept)

found = [entry.split()[-1].decode() for entry in log if entry.startswith(OURS)]
released = ["2.4.0", "2.4.1", "2.4.2"]
print("signed in our name                 ", ", ".join(found))
print("not released by us                 ", ", ".join(v for v in found if v not in released))
