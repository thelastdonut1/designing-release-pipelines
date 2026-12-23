"""Look at a published release the way a customer does: no token, no API, only the public addresses.

Usage: python outside.py ADDRESS LIST [NEWEST TAG]
  ADDRESS   where the files are, e.g. https://github.com/OWNER/REPO/releases/download/v2.4.1
  LIST      a local file with one "sha256  name" per line, kept from the build, not downloaded
  NEWEST    the address that customers' copies follow to find the newest release
  TAG       what that address should lead to
"""
import hashlib, sys, time, urllib.error, urllib.request


def fetch(url, patience=60):
    with urllib.request.urlopen(url, timeout=patience) as reply:
        digest, size = hashlib.sha256(), 0
        while block := reply.read(1 << 20):
            digest.update(block)
            size += len(block)
        return digest.hexdigest(), size, reply.url


def check(address, wanted):
    """Return what a customer would trip over, and how many bytes it took to find out."""
    problems, total = [], 0
    for name, digest in wanted.items():
        try:
            got, size, _ = fetch(f"{address}/{name}")
        except urllib.error.HTTPError as error:
            problems.append(f"{name}: {error.code}")
        except OSError as error:
            problems.append(f"{name}: {error}")
        else:
            total += size
            if got != digest:
                problems.append(f"{name}: not the bytes we built")
    return problems, total


def newest(address, tag, attempts=1, wait=30):
    """Follow the 'newest' address until it leads to our tag. Caches may take a while."""
    for attempt in range(attempts):
        try:
            if fetch(address)[2].rstrip("/").endswith(f"/{tag}"):
                return True
        except OSError:
            pass                            # an error or no answer: not there yet
        if attempt + 1 < attempts:
            time.sleep(wait)
    return False


def read_list(path):
    with open(path, encoding="utf-8") as lines:
        return {name: digest for digest, name in (line.split() for line in lines if line.strip())}


if __name__ == "__main__":
    address, wanted = sys.argv[1], read_list(sys.argv[2])
    start = time.monotonic()
    problems, total = check(address, wanted)
    print(f"{len(wanted) - len(problems)} of {len(wanted)} files arrived as built, "
          f"{total / 1e6:.0f} MB in {time.monotonic() - start:.0f} s")
    if len(sys.argv) > 4 and not newest(sys.argv[3], sys.argv[4]):
        problems.append(f"{sys.argv[3]} does not lead to {sys.argv[4]}")
    print("\n".join(problems) or "nothing wrong from out here")
    sys.exit(bool(problems))
