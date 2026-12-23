"""A private storage bucket, standard library only. It forgets everything when it stops."""
import hashlib, hmac, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, quote, unquote, urlsplit

HISTORY = {}                                     # name -> every version, oldest first
LOCK = threading.Lock()
SECRETS = {"pipeline": b"known to the build server", "helpdesk": b"known to support"}
RULES = [                                        # effect, who, method, names starting with
    ("allow", "pipeline", "PUT", "larkspur/"),
    ("allow", "helpdesk", "GET", "larkspur/"),
    ("deny", "*", "GET", "larkspur/symbols/"),
]


def permitted(who, method, name):
    effects = {effect for effect, whom, verb, prefix in RULES
               if whom in (who, "*") and verb == method and name.startswith(prefix)}
    return "allow" in effects and "deny" not in effects


def sign(who, method, name, expires):
    message = f"{who}\n{method}\n{name}\n{expires}".encode()
    return hmac.new(SECRETS[who], message, hashlib.sha256).hexdigest()


def signed_link(who, method, name, seconds):
    expires = str(int(time.time()) + seconds)
    sig = sign(who, method, name, expires)
    return f"/{quote(name)}?who={who}&expires={expires}&sig={sig}"


def allowed(method, name, link):
    who, expires, sig = (link.get(field, "") for field in ("who", "expires", "sig"))
    if who not in SECRETS:
        return False
    if not hmac.compare_digest(sig.encode(), sign(who, method, name, expires).encode()):
        return False                             # made without the secret, or altered since
    return time.time() < int(expires) and permitted(who, method, name)


def current(name):
    return HISTORY.get(name, [None])[-1]


class Bucket(BaseHTTPRequestHandler):
    def do_PUT(self):
        name, link = self.target()
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length)
        if not allowed("PUT", name, link):
            return self.reply(403, b"AccessDenied")
        if len(body) < length:
            return self.reply(400, b"IncompleteBody")
        with LOCK:
            taken = current(name) is not None
            if taken and self.headers.get("If-None-Match") == "*":
                return self.reply(412, b"PreconditionFailed")
            HISTORY.setdefault(name, []).append(body)
        self.reply(200, b"OK")

    def do_GET(self):
        name, link = self.target()
        if not allowed("GET", name, link):
            return self.reply(403, b"AccessDenied")
        if current(name) is None:
            return self.reply(404, b"NoSuchKey")
        self.reply(200, current(name))

    def do_DELETE(self):
        name, link = self.target()
        if not allowed("DELETE", name, link):
            return self.reply(403, b"AccessDenied")
        HISTORY.setdefault(name, []).append(None)      # a delete marker
        self.reply(200, b"OK")

    def target(self):
        url = urlsplit(self.path)
        return unquote(url.path[1:]), dict(parse_qsl(url.query))

    def reply(self, status, body=b""):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 9000), Bucket).serve_forever()
