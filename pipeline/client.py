"""Talking to the bucket: as a stranger with fetch(), as the owner with a Bucket."""
import http.client
import json
import re
import socket
import threading
import time
from contextlib import suppress
from email.message import Message
from email.utils import parsedate_to_datetime
from urllib.parse import quote, unquote, urlsplit

from pipeline.bucket import INDEX, signature
from pipeline.common import Stop, sha256, to_json


def send(method: str, url: str, body: bytes | None = None, headers: dict | None = None,
         limit: int = 50_000_000, seconds: float = 60) -> tuple[int, Message, bytes]:
    """One HTTP request: status, headers and body.

    Raises OSError if the answer doesn't come, breaks off, or isn't complete in `seconds`.
    That holds for the whole exchange. When the time is up an alarm hangs up, even if the
    server still sends a byte now and then. And of a body we read one byte more than
    `limit` at most, so that no server can fill up the memory.
    """
    host, deadline = urlsplit(url).netloc, time.monotonic() + seconds
    line = http.client.HTTPConnection(host, timeout=seconds)
    try:
        line.connect()
        alarm = threading.Timer(deadline - time.monotonic(), line.sock.shutdown,
                                [socket.SHUT_RDWR])
        alarm.start()
        try:
            line.request(method, url.split(host, 1)[1], body, headers or {})
            reply = line.getresponse()
            data = reply.read(limit + 1)
        finally:
            alarm.cancel()
        if time.monotonic() >= deadline or (reply.length and len(data) <= limit):
            raise ConnectionError("the answer broke off")       # or the alarm cut it short
        return reply.status, reply.headers, data
    except (OSError, http.client.HTTPException) as error:
        if time.monotonic() < deadline:
            raise ConnectionError(f"no proper answer: {error}") from error
        raise TimeoutError(f"the answer was not complete in {seconds:.0f} seconds")
    finally:
        line.close()


def fetch(url: str, limit: int = 1_000_000, seconds: float = 60) -> bytes:
    """Read as a stranger, with nothing but the link.

    How much we read and how long we wait is up to us and not to the server. If it is busy
    and says when to come back, we do that, unless it is later than we want to wait.
    """
    key, deadline = unquote(urlsplit(url).path[1:]), time.monotonic() + seconds
    while True:
        try:
            left = max(deadline - time.monotonic(), 0.1)
            status, headers, body = send("GET", url, limit=limit, seconds=left)
        except OSError as error:
            raise Stop(f"no answer for {key}: {error}") from error
        if status not in (429, 503):
            break
        pause = asked_to_wait(headers.get("Retry-After"))
        if time.monotonic() + pause > deadline:
            raise Stop(f"the bucket is busy for {pause:.0f} more seconds. Try again later")
        time.sleep(pause)
    if status != 200:
        raise Stop(f"the bucket answered {status} {body.decode(errors='replace')}: {key}")
    if len(body) > limit:
        raise Stop(f"the bucket sent more than the {limit} bytes that {key} should have")
    return body


def public_index(url: str, seconds: float = 60) -> dict:
    """The index as a stranger gets it. Some other page with a 200 on it doesn't count."""
    body = fetch(f"{url}/{INDEX}", seconds=seconds)
    try:
        index = json.loads(body)
        return {"channels": index["channels"], "releases": index["releases"]}
    except (ValueError, LookupError, TypeError):
        raise Stop(f"the answer to a request for {INDEX} is something else") from None


def asked_to_wait(retry_after: str | None) -> float:
    """Retry-After holds seconds or a date. If it holds neither, we wait five seconds."""
    if re.fullmatch("[0-9]{1,9}", retry_after or ""):
        return int(retry_after)
    with suppress(TypeError, ValueError):
        return max(parsedate_to_datetime(retry_after).timestamp() - time.time(), 0)
    return 5


class Bucket:
    """The owner's side."""

    def __init__(self, url: str, secret: bytes):
        self.url, self.secret = url, secret

    def link(self, method: str, key: str, seconds: int = 300) -> str:
        """A signed link. Whoever holds it can make this one request until it expires."""
        expires = str(int(time.time()) + seconds)
        code = signature(self.secret, method, key, expires)
        return f"{self.url}/{quote(key)}?expires={expires}&sig={code}"

    def request(self, method: str, key: str, body: bytes | None = None,
                headers: dict | None = None) -> tuple[int, str, bytes]:
        """One request, tried three times if no answer comes back.

        No answer doesn't mean that nothing happened. A write can be done before the line
        goes dead, and then the second try gets a 412 that our own first try caused. So the
        methods below take a 412 as a reason to look, and not as a failure.
        """
        for wait in (0.1, 1, None):
            try:
                status, answer, data = send(method, self.link(method, key), body, headers)
                return status, answer.get("ETag", "").strip('"'), data
            except OSError:
                if wait is None:
                    raise
                time.sleep(wait)

    def create(self, key: str, body: bytes) -> None:
        """Store a new object. Again with the same bytes is fine, with others an error."""
        status, etag, _ = self.request("PUT", key, body, {"If-None-Match": "*"})
        if status == 412:
            status, etag, _ = self.request("HEAD", key)
        if status != 200:
            raise Stop(f"the bucket answered {status} to a write of {key}")
        if etag != sha256(body):
            raise Stop(f"{key} is already there, with different bytes")

    def index(self) -> tuple[dict, str | None]:
        """What is published, and the hash of the index we read (None if there is none)."""
        status, etag, body = self.request("GET", INDEX)
        if status == 404:
            return {"channels": {}, "releases": {}, "moves": []}, None
        if status != 200:
            raise Stop(f"the bucket answered {status} for {INDEX}")
        return json.loads(body), etag

    def change_index(self, change) -> None:
        """The only way anything becomes visible: one write, over the version we just read.

        `change` edits the index and returns True, or returns False if nothing is left to
        do, or raises Stop. If somebody else writes in between, we read and ask it again.
        """
        for _ in range(10):
            index, etag = self.index()
            if not change(index):
                return
            condition = {"If-Match": f'"{etag}"'} if etag else {"If-None-Match": "*"}
            status, _, _ = self.request("PUT", INDEX, to_json(index), condition)
            if status == 200:
                return
            if status != 412:
                raise Stop(f"the bucket answered {status} to a change of {INDEX}")
        raise Stop(f"{INDEX} changed under us ten times in a row")
