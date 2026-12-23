"""An updater that has to show a customer's code. Chapter 4 built the other side, the front desk.

Three servers on this machine: the publisher's page with the signed manifest, which anybody may read,
the front desk, which knows the codes, and the bucket, which only asks for a valid link.
Needs the `cryptography` package, because it runs the same check as checklist.py.
"""
import hashlib, hmac, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from checklist import TODAY, Refused, check, publish
from polite import HOUR, fetch

CUSTOMERS = {"code-17": ["2.4.3", "2.5.0", "2.5.1"],     # a customer's code -> what it opens
             "code-23": ["2.4.3"]}                       # cut off before 2.5.0 came out
OPEN_TO_ALL = ["2.5.1"]                                  # it closes a hole
SHARED = b"known to the front desk and the bucket"
LIFETIME = 300                                           # seconds that a link lasts
FRONT_DESK = BUCKET = PAGE = ""                          # filled in when the servers start


# ---- the installed copy -------------------------------------------------------------
def ask(name: str, size: int, code: str) -> bytes:
    """Fetch a file from the front desk, which sends us on to a signed link."""
    request = urllib.request.Request(f"{FRONT_DESK}/{name}")
    request.add_unredirected_header("Authorization", f"Bearer {code}")  # not for the bucket
    return fetch(request, limit=size, seconds=HOUR)     # a slow line needs its time


def update(state: dict, code: str) -> str:
    body, signature = (fetch(f"{PAGE}/{name}", limit=16_384)
                       for name in ("latest.json", "latest.sig"))        # open to everybody
    manifest = check(state, body, signature, TODAY)
    version = manifest["version"]
    try:
        files = {name: ask(f"{version}/{name}", promised["size"], code)
                 for name, promised in manifest["files"].items()}
    except urllib.error.HTTPError as error:
        if error.code != 403 or not error.url.startswith(FRONT_DESK):
            raise                                        # the bucket says 403 to a link that is too old
        return f"stays on {state['runs']}, says: {version} is out, but updates have ended for this code"
    for name, promised in manifest["files"].items():
        if hashlib.sha256(files[name]).hexdigest() != promised["sha256"]:
            raise Refused(f"{name} is not the file in the manifest")
    state["runs"] = version
    return f"installs {version}"


# ---- the three servers ----------------------------------------------------------------
class Server(BaseHTTPRequestHandler):
    files: dict[str, bytes] = {}

    def answer(self, status: int, body: bytes = b"", **headers: str) -> None:
        self.send_response(status)
        for name, value in {**headers, "Content-Length": str(len(body))}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


class Page(Server):
    def do_GET(self) -> None:
        self.answer(200, self.files[self.path])


def seal(path: str, until: str) -> str:
    return hmac.new(SHARED, f"GET\n{path}\n{until}".encode(), hashlib.sha256).hexdigest()


class FrontDesk(Server):
    def do_GET(self) -> None:
        code, version = self.headers.get("Authorization", "").removeprefix("Bearer "), self.path.split("/")[1]
        if version not in CUSTOMERS.get(code, []) + OPEN_TO_ALL:
            return self.answer(403)
        until = str(int(time.time()) + LIFETIME)
        self.answer(302, Location=f"{BUCKET}{self.path}?until={until}&seal={seal(self.path, until)}")


class Bucket(Server):
    shown: set = set()

    def do_GET(self) -> None:
        self.shown.add(self.headers.get("Authorization"))
        url = urlsplit(self.path)
        link = {name: values[0] for name, values in parse_qs(url.query).items()}
        if not hmac.compare_digest(seal(url.path, link["until"]), link["seal"]) or time.time() > int(link["until"]):
            return self.answer(403)
        self.answer(200, self.files[url.path])


def start(handler: type) -> str:
    server = ThreadingHTTPServer(("localhost", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://localhost:{server.server_address[1]}"


def release(number: int, version: str, security: int) -> None:
    everything = {name: b"".join(pieces) for name, pieces in publish(number, version, "1.2", security, TODAY).items()}
    Page.files = {f"/{name}": everything.pop(name) for name in ("latest.json", "latest.sig")}
    Bucket.files = {f"/{version}/{name}": data for name, data in everything.items()}


def everybody_asks(event: str, copies: dict) -> None:
    print(event)
    for code, state in copies.items():
        try:
            said = update(state, code)
        except Refused as why:
            said = f"REFUSED: {why}"
        print(f"  {code}  {said}")


if __name__ == "__main__":
    PAGE, FRONT_DESK, BUCKET = start(Page), start(FrontDesk), start(Bucket)
    copies = {code: {"runs": "2.4.3", "seen": 43, "floor": 4} for code in CUSTOMERS}
    release(44, "2.5.0", security=4)
    everybody_asks("2.5.0 comes out", copies)
    release(45, "2.5.1", security=5)
    everybody_asks("2.5.1 comes out. It closes a hole, so the front desk gives it to everyone", copies)
    for state in copies.values():
        state["runs"] = "2.4.3"
    Bucket.files["/2.5.1/larkspur.zip"] = b"Larkspur 6.6.6"
    everybody_asks("the same day, if somebody had swapped the file in the bucket", copies)
    print("codes that the bucket was shown:", Bucket.shown - {None} or "none")
