"""Step 2: whole uploads only, and every request signed by a caller the bucket knows."""
import hashlib, hmac, time
from urllib.parse import quote
import bucket_open
from bucket_open import OBJECTS

SECRETS = {"pipeline": b"known to the build server", "helpdesk": b"known to support"}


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
    return time.time() < int(expires)            # genuine, but is it still good?


class Bucket(bucket_open.Bucket):
    def do_PUT(self):
        name, link = self.target()
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length)
        if not allowed("PUT", name, link):
            return self.reply(403, b"AccessDenied")
        if len(body) < length:
            return self.reply(400, b"IncompleteBody")
        OBJECTS[name] = body
        self.reply(200, b"OK")

    def do_GET(self):
        name, link = self.target()
        if not allowed("GET", name, link):
            return self.reply(403, b"AccessDenied")
        if name not in OBJECTS:
            return self.reply(404, b"NoSuchKey")
        self.reply(200, OBJECTS[name])
