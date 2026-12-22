"""A private bucket in one file, standard library only."""
import hashlib, hmac, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

SECRET = b"only-the-bucket-owner-has-this"
DISK = Path("bucket-data")
LOCK = threading.Lock()


def sign(method: str, key: str, expires: str) -> str:
    message = f"{method}\n{key}\n{expires}".encode()
    return hmac.new(SECRET, message, hashlib.sha256).hexdigest()


def signed_url(method: str, key: str, seconds: int) -> str:
    expires = str(int(time.time()) + seconds)
    query = f"expires={expires}&sig={sign(method, key, expires)}"
    return f"http://127.0.0.1:9000/{quote(key)}?{query}"


class Bucket(BaseHTTPRequestHandler):
    def reply(self, status: int, body: bytes = b"") -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def open_key(self) -> Path | None:
        """Return where the object lives on disk, or None if the caller has no permission."""
        url = urlsplit(self.path)
        key, query = unquote(url.path[1:]), parse_qs(url.query)
        expires = query.get("expires", [""])[0]
        given = query.get("sig", [""])[0]
        if not hmac.compare_digest(given.encode(), sign(self.command, key, expires).encode()):
            return None
        if time.time() > int(expires):
            return None
        return DISK / hashlib.sha256(key.encode()).hexdigest()

    def do_GET(self) -> None:
        path = self.open_key()
        if path is None:
            self.reply(403, b"AccessDenied")
        elif not path.exists():
            self.reply(404, b"NoSuchKey")
        else:
            self.reply(200, path.read_bytes())

    def do_PUT(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        path = self.open_key()
        if path is None:
            return self.reply(403, b"AccessDenied")
        with LOCK:
            if self.headers.get("If-None-Match") == "*" and path.exists():
                return self.reply(412, b"PreconditionFailed")
            path.write_bytes(body)
        self.reply(200, b"OK")

    def log_message(self, *args) -> None:
        pass


def serve(handler=Bucket) -> ThreadingHTTPServer:
    DISK.mkdir(exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 9000), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
