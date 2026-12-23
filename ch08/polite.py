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


def named(code: int) -> str:
    """The code with its usual name. The server's own words stay out of our messages, because anybody may have written them."""
    return f"{code} {http.client.responses.get(code, 'is not a code we know')}"


def look(url: str, failures: int) -> tuple[bytes | None, str, int, float]:
    """Ask once. Returns the reply, what went wrong, failures in a row, seconds until the next look."""
    retry_after = None
    try:
        if data := fetch(url, limit=16_384):
            return data, "", 0, seconds_to_wait(0)
        trouble = "an empty reply"
    except urllib.error.HTTPError as error:              # it answered, with a no
        trouble, retry_after = named(error.code), error.headers.get("Retry-After")
    except OSError as error:                             # no answer, or a proxy said no
        trouble = str(getattr(error, "reason", error))
        if refused := re.match("Tunnel connection failed: ([0-9]{3})", trouble):
            trouble = named(int(refused[1]))
    except (ValueError, http.client.HTTPException):      # nonsense
        trouble = "not a proper answer"
    return None, trouble, failures + 1, seconds_to_wait(failures + 1, retry_after)
