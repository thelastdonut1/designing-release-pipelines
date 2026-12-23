"""How the updater talks to its server: limits on time and size, and longer waits after trouble."""
import http.client, random, re, time, urllib.error, urllib.request

HOUR = 3600


def fetch(url, limit: int, seconds: float = 30) -> bytes:
    """At most `limit` bytes, 10 seconds of silence, and `seconds` for the body."""
    data, give_up = b"", time.monotonic() + seconds
    with urllib.request.urlopen(url, timeout=10) as reply:
        while piece := reply.read1(65536):               # take what has arrived
            data += piece
            if len(data) > limit:
                raise OSError(f"more than {limit:,} bytes")
            if time.monotonic() > give_up:
                raise OSError(f"not finished after {seconds} seconds")
    return data


def seconds_to_wait(failures: int, retry_after: str | None = None) -> float:
    """Up to an hour when all is well. Each failure in a row doubles it, up to a day."""
    longest = min(HOUR * 2 ** failures, 24 * HOUR)
    wait = random.uniform(longest / 2, longest)
    if re.fullmatch("[0-9]{1,9}", retry_after or ""):    # seconds. We ignore a date
        wait += min(int(retry_after), 24 * HOUR)         # the server may ask for more
    return wait


def look(url: str, failures: int) -> tuple[bytes | None, str, int, float]:
    """Ask once. Returns the reply, what went wrong, failures in a row, seconds until the next look."""
    retry_after = None
    try:
        return fetch(url, limit=16_384), "", 0, seconds_to_wait(0)
    except urllib.error.HTTPError as error:              # it answered, with a no
        trouble, retry_after = f"{error.code} {error.reason}", error.headers.get("Retry-After")
    except (OSError, ValueError, http.client.HTTPException) as error:     # no proper answer, or nonsense
        trouble = str(getattr(error, "reason", error))
    return None, trouble, failures + 1, seconds_to_wait(failures + 1, retry_after)
