"""Step 9, publish: one write, and the release exists.

Takes in:       index.json as it is now.
Leaves behind:  index.json with one more release in it, and beta pointing at that.
Run again:      if the index names this attempt already, nothing is left to do.

Two attempts at one version can both get this far. Both read the index, both try to replace
what they read, and the bucket lets one of them. The other one looks again, finds the
number taken, and stops.
"""
from pipeline.common import Stop, now, order, sha256


def point(index: dict, channel: str, version: str) -> None:
    """Move a channel, and write down when it moved and from where."""
    before = index["channels"].get(channel)
    index["channels"][channel] = version
    index["moves"].append({"at": now(), "channel": channel, "from": before, "to": version})


def entry(run) -> dict:
    """What the index says about this attempt once it is published."""
    return {"prefix": run.prefix, "manifest_sha256": sha256(run.read("manifest.json"))}


def perform(run) -> str:
    ours = entry(run)

    def change(index: dict) -> bool:
        published = index["releases"].get(run.version)
        if published == ours:
            return False                    # an earlier try got through and died later
        if published:
            raise Stop(f"another run published {run.version}, from {published['prefix']}")
        index["releases"][run.version] = ours
        beta = index["channels"].get("beta")
        if beta is None or order(run.version) > order(beta):
            point(index, "beta", run.version)   # a fix for an old line moves nobody
        return True

    run.bucket.change_index(change)
    beta = run.bucket.index()[0]["channels"]["beta"]
    return f"index.json names {run.version}, and beta is {beta}"
