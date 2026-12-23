"""Look at a published release the way a customer does: no token, no API, only the public addresses.

Usage: python outside.py ADDRESS LIST [--newest ADDRESS --version 2.4.1] [--minutes 10]
  ADDRESS     where the files are, e.g. https://github.com/OWNER/REPO/releases/download/v2.4.1
  LIST        a local file with one "sha256  name" per line, kept from the build, not downloaded
  --newest    the address that customers ask for the newest version: one that leads on to its page, such as
              https://github.com/OWNER/REPO/releases/latest, or a small JSON file with "version" in it
  --version   the version that it should name, or its tag. A higher one is right too, because this release may
              be a fix for an old line, or somebody may have started an old run again
  --minutes   keep asking for so long before anything counts as wrong, because caches need a while
Exits with 1 if a customer would trip over something.
"""
import argparse, hashlib, http.client, json, re, sys, time, urllib.request
from urllib.parse import quote, unquote

TROUBLE = OSError, http.client.HTTPException            # an error status, a dead connection, silence, nonsense


def fetch(url):
    """The hash and the size of what a stranger gets. The limit is on silence, not on the whole download."""
    with urllib.request.urlopen(url, timeout=60) as reply:
        digest, size = hashlib.sha256(), 0
        while block := reply.read(1 << 20):
            digest.update(block)
            size += len(block)
        return digest.hexdigest(), size


def newest(address):
    """The version that this address names: in the JSON file, or in the address of the page that it leads to."""
    with urllib.request.urlopen(address, timeout=60) as reply:
        try:
            return str(json.load(reply)["version"])
        except ValueError:                              # a page and not JSON
            page = unquote(reply.url).rstrip("/")
    if tag := page.partition("/releases/tag/")[2]:      # GitHub, where it may be the tag of another product
        return tag
    end = page.rpartition("/")[2]
    return end[re.search(r"\d|$", end).start():] or end


def parts(tag):
    """viewer/v2.4.1 is the product viewer/ and a number that can be compared."""
    folder, _, name = tag.rpartition("/")
    return (folder, re.split(r"v?\d", name, maxsplit=1)[0]), [int(n) for n in re.findall(r"\d+", name)[:3]]


def look(address, wanted, newest_at=None, version=None):
    """What a customer would trip over, by name, and how many bytes it took to find out."""
    problems, total = {}, 0
    for name, digest in wanted.items():
        try:
            got, size = fetch(f"{address}/{quote(name)}")
            total += size
            if got != digest:
                problems[name] = "not the bytes we built"
        except TROUBLE as error:
            problems[name] = getattr(error, "code", error)
    if newest_at:
        try:
            found = newest(newest_at)
            (product, number), (ours, least) = parts(found), parts(version)
            if product != ours or number < least:
                problems[newest_at] = f"names {found}, not {version}"
        except (*TROUBLE, KeyError, TypeError) as error:
            problems[newest_at] = getattr(error, "code", error)
    return problems, total


def look_until_right(address, wanted, newest_at, version, minutes, pause=15):
    """Ask again for whatever was wrong, until nothing is or the time is up."""
    end = time.monotonic() + 60 * minutes
    problems, total = look(address, wanted, newest_at, version)
    while problems and time.monotonic() < end:
        time.sleep(pause)
        again = {name: digest for name, digest in wanted.items() if name in problems}
        problems, more = look(address, again, newest_at if newest_at in problems else None, version)
        total += more
    return problems, total


def read_list(path):
    """Two columns, as sha256sum writes them. A name may have spaces in it."""
    with open(path, encoding="utf-8") as lines:
        pairs = [line.split(maxsplit=1) for line in lines if line.strip()]
        return {name.strip().removeprefix("*"): digest for digest, name in pairs}


if __name__ == "__main__":
    ask = argparse.ArgumentParser()
    ask.add_argument("address")
    ask.add_argument("list")
    ask.add_argument("--newest")
    ask.add_argument("--version")
    ask.add_argument("--minutes", type=float, default=0)
    o = ask.parse_args()
    if bool(o.newest) != bool(o.version):
        ask.error("--newest and --version belong together")
    wanted, start = read_list(o.list), time.monotonic()
    problems, total = look_until_right(o.address, wanted, o.newest, o.version, o.minutes)
    print(f"{len(wanted) - sum(name in problems for name in wanted)} of {len(wanted)} files arrived as built, "
          f"{total / 1e6:.0f} MB in {time.monotonic() - start:.0f} s")
    print("\n".join(f"{name}: {why}" for name, why in problems.items()) or "nothing wrong from out here")
    sys.exit(bool(problems) or not wanted)
