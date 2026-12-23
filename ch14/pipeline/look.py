"""Step 10, look: downloads the release again, as a stranger, now that it is public.

Takes in:       the bucket's address, and the public key. No secret, and no signed link.
Leaves behind:  nothing.
Run again:      it only reads.

`verify` came in by the publisher's door. Customers use another one. It can be locked, or
have a cache in front of it that still shows the old index. So this asks again for a while.
If that doesn't help, it stops, and the release stays: it is out, and can't be called back.
"""
import time

from pipeline.bucket import INDEX
from pipeline.client import public_index
from pipeline.common import Stop
from pipeline.publish import entry
from pipeline.verify import check_release

GIVING_UP = """{}
         {} is out all the same, and somebody may have it, so don't delete it. Repair
         what is in the way and give the same command again, or release a newer version"""


def as_a_stranger(run) -> int:
    url = run.bucket.url
    if public_index(url)["releases"].get(run.version) != entry(run):
        raise Stop(f"the public {INDEX} doesn't name this build of {run.version}")
    return check_release(run, lambda name: f"{url}/{run.prefix}{name}")


def perform(run) -> str:
    give_up, wait = time.monotonic() + run.patience, 1
    while True:
        try:
            count = as_a_stranger(run)
            return f"a stranger gets {count} files, all as signed, and the zip runs"
        except Stop as reason:
            if time.monotonic() + wait > give_up:
                raise Stop(GIVING_UP.format(reason, run.version)) from None
            if wait == 1:
                print(f"  look      not yet: {reason}", flush=True)
        time.sleep(wait)
        wait = min(2 * wait, 30)
