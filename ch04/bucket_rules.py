"""Step 3: rules say what each caller may do, and an upload can ask for a free name."""
import hmac, threading, time
import bucket_open
from bucket_open import OBJECTS
from bucket_signed import SECRETS, sign, signed_link

LOCK = threading.Lock()
RULES = [                                        # effect, who, method, names starting with
    ("allow", "pipeline", "PUT", "larkspur/"),
    ("allow", "helpdesk", "GET", "larkspur/"),
    ("deny", "*", "GET", "larkspur/symbols/"),
]


def permitted(who, method, name):
    effects = {effect for effect, whom, verb, prefix in RULES
               if whom in (who, "*") and verb == method and name.startswith(prefix)}
    return "allow" in effects and "deny" not in effects


def allowed(method, name, link):
    who, expires, sig = (link.get(field, "") for field in ("who", "expires", "sig"))
    if who not in SECRETS:
        return False
    if not hmac.compare_digest(sig.encode(), sign(who, method, name, expires).encode()):
        return False                             # made without the secret, or altered since
    return time.time() < int(expires) and permitted(who, method, name)


class Bucket(bucket_open.Bucket):
    def do_PUT(self):
        name, link = self.target()
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length)
        if not allowed("PUT", name, link):
            return self.reply(403, b"AccessDenied")
        if len(body) < length:
            return self.reply(400, b"IncompleteBody")
        with LOCK:
            if name in OBJECTS and self.headers.get("If-None-Match") == "*":
                return self.reply(412, b"PreconditionFailed")
            OBJECTS[name] = body
        self.reply(200, b"OK")

    def do_GET(self):
        name, link = self.target()
        if not allowed("GET", name, link):
            return self.reply(403, b"AccessDenied")
        if name not in OBJECTS:
            return self.reply(404, b"NoSuchKey")
        self.reply(200, OBJECTS[name])
