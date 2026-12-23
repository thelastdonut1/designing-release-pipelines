"""A private bucket: the server. The side that talks to it is in client.py.

Files live under names, called keys. For every request the server decides who may do what:

  - The owner sends a signed link: a code made from the method, the key, an expiry time and
    a secret that only the owner and the server have. Everybody else is a stranger.
  - A stranger may read index.json, and the releases that index.json names. So a release
    becomes public when that one file changes, and not file by file during the upload.
  - Every write says what it expects to find. "If-None-Match: *" expects nothing there.
    "If-Match" expects the version that was read. If that is wrong, the answer is 412.
  - Only index.json can be replaced. Published releases and evidence can't be deleted.
"""
import hashlib
import hmac
import json
import os
import secrets
import shutil
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

from pipeline.common import sha256

INDEX = "index.json"


def signature(secret: bytes, method: str, key: str, expires: str) -> str:
    message = f"{method}\n{key}\n{expires}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


class Store:
    """The disk behind the server. A key is a folder, its versions are files: 1, 2, 3."""

    def __init__(self, root: Path):
        self.root = root

    def folder(self, key: str) -> Path:
        return self.root / (quote(key, safe="") + ".versions")

    def newest(self, key: str) -> tuple[int, bytes | None]:
        """The number and the contents of the newest version, or (0, None)."""
        folder = self.folder(key)
        names = [path.name for path in folder.iterdir()] if folder.exists() else []
        number = max((int(name) for name in names if name.isdigit()), default=0)
        return number, (folder / str(number)).read_bytes() if number else None

    def add_version(self, key: str, body: bytes, expected: str | None) -> bool:
        """Write the next version if the newest one has the hash `expected` (None: if there
        is no version at all). Two writers can try at once, even from two processes."""
        number, current = self.newest(key)
        if (None if current is None else sha256(current)) != expected:
            return False
        folder = self.folder(key)
        folder.mkdir(parents=True, exist_ok=True)
        unfinished = folder / f"unfinished-{secrets.token_hex(8)}"
        unfinished.write_bytes(body)
        try:
            os.link(unfinished, folder / str(number + 1))   # one step; fails if it exists
            return True
        except FileExistsError:                             # another writer was faster
            return False
        finally:
            unfinished.unlink()

    def is_public(self, key: str) -> bool:
        index = self.newest(INDEX)[1]
        releases = json.loads(index)["releases"].values() if index else []
        return key == INDEX or any(key.startswith(r["prefix"]) for r in releases)


class Handler(BaseHTTPRequestHandler):
    def answer(self, status: int, body: bytes = b"", etag: str = "") -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        if etag:
            self.send_header("ETag", f'"{etag}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def who_asks(self) -> tuple[str, bool]:
        """The key, and whether the owner signed exactly this request."""
        url = urlsplit(self.path)
        key, query = unquote(url.path[1:]), parse_qs(url.query)
        expires, code = query.get("expires", [""])[0], query.get("sig", [""])[0]
        right = signature(self.server.secret, self.command, key, expires)
        signed = hmac.compare_digest(code.encode(), right.encode())
        return key, signed and time.time() < int(expires)

    def do_GET(self) -> None:
        key, owner = self.who_asks()
        if not owner and not self.server.store.is_public(key):
            return self.answer(403, b"AccessDenied")
        body = self.server.store.newest(key)[1]
        if body is None:
            return self.answer(404, b"NoSuchKey")
        self.answer(200, body, sha256(body))

    do_HEAD = do_GET

    def do_PUT(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        key, owner = self.who_asks()
        if len(body) < length:                              # the sender died halfway
            return self.answer(400, b"IncompleteBody")
        if owner and self.headers.get("If-None-Match") == "*":
            expected = None
        elif owner and key == INDEX and self.headers.get("If-Match"):
            expected = self.headers["If-Match"].strip('"')
        else:                                               # a stranger, or no condition
            return self.answer(403, b"AccessDenied")
        if not self.server.store.add_version(key, body, expected):
            return self.answer(412, b"PreconditionFailed")
        self.answer(200, etag=sha256(body))

    def do_DELETE(self) -> None:
        key, owner = self.who_asks()
        store = self.server.store
        if not owner or store.is_public(key) or key.startswith("evidence/"):
            return self.answer(403, b"AccessDenied")
        shutil.rmtree(store.folder(key), ignore_errors=True)
        self.answer(200)

    def log_message(self, *args) -> None:
        pass


class Server(ThreadingHTTPServer):
    """Python's server, but it doesn't ask the network what 127.0.0.1 is called. Nobody
    needs to know, and on GitHub's Macs the question took 35 seconds at every start."""

    def server_bind(self) -> None:
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


@contextmanager
def serve(folder: Path):
    """Run the server while the `with` block lasts. Gives its address and its secret.

    The system picks a free port. The secret is new every time, so none is kept on disk.
    """
    server = Server(("127.0.0.1", 0), Handler)
    server.store, server.secret = Store(folder), secrets.token_bytes(32)
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", server.secret
    finally:
        server.shutdown()
        server.server_close()
