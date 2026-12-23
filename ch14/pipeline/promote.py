"""Promote: gives a release that beta customers already have to everybody else.

Takes in:       index.json, and a version that is in it.
Leaves behind:  index.json with two channels moved, or one: the version's own line, such
                as 2.4 for 2.4.1, and stable, unless something newer is stable already.
Run again:      if both point there already, nothing is left to do.

Nothing is built, copied or signed, so customers get the bytes that beta customers tried.
`release` doesn't do this by itself. What belongs in between is time, and a person who
decides. The line's channel is for customers who stay behind. When 2.3.1 repairs an old
line, they get it by asking for 2.3, and nobody on stable is moved back to it.
"""
from pipeline import archive
from pipeline.common import Stop, order
from pipeline.publish import point


def perform(bucket, version: str) -> str:
    line = version.rsplit(".", 1)[0]

    def change(index: dict) -> bool:
        channels = index["channels"]
        if version not in index["releases"]:
            raise Stop(f"{version} is not published, so it can't be promoted")
        if order(version) < order(channels.get(line, version)):
            raise Stop(f"{line} is {channels[line]} already, and customers don't go back. "
                       "Release a newer version")
        behind = [channel for channel in (line, "stable")
                  if order(channels.get(channel, "0")) < order(version)]
        for channel in behind:
            point(index, channel, version)
        return bool(behind)

    bucket.change_index(change)
    archive.keep_index(bucket)
    channels = bucket.index()[0]["channels"]
    return f"stable is {channels['stable']}, and {line} is {channels[line]}"
