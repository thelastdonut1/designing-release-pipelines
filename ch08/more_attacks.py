"""Attacks on the finished updater that checklist.py doesn't try. Takes about 45 seconds.

The first version of the updater fell for most of them. Its old rules are kept here, next to the new ones.
Needs the `cryptography` package for Ed25519 signatures.
"""
import http.client, itertools, json, socketserver, subprocess, sys, threading, time, urllib.error
from datetime import datetime

import checklist, notice, polite, private
from checklist import DAY, OURS, TODAY, Refused, check, publish


# ---- without a network ----------------------------------------------------------------
def first_check(state: dict, *args, by_hand=False) -> dict:
    """The first version didn't remember the number of a manifest that came by hand."""
    seen = state["seen"]
    manifest = check(state, *args, by_hand=by_hand)
    if by_hand:
        state["seen"] = seen
    return manifest


def offer(rule, state: dict, server: dict, now: datetime, **how) -> str:
    try:
        return f"goes to {rule(state, server['latest.json'][0], server['latest.sig'][0], now, **how)['version']}"
    except (Refused, KeyError) as why:
        return f"refuses, {type(why).__name__}: {why}"


installed, newer = (publish(number, version, "1.2", security=4, signed_on=TODAY)
                    for number, version in ((43, "2.4.3"), (44, "2.5.0")))
print("2.5.0 (manifest 44) arrives on a stick. Then a server replays manifest 43")
for name, rule in (("first version", first_check), ("now", check)):
    state = {"seen": 43, "floor": 4}
    offer(rule, state, newer, TODAY, by_hand=True)
    print(f"  {name:16}{offer(rule, state, installed, TODAY + DAY)}")

fields = json.loads(newer["latest.json"][0]); del fields["security"]
body = json.dumps(fields).encode()
print("a genuine manifest from before there was a security number")
print(f"  {'now':16}{offer(check, {'seen': 43, 'floor': 4}, {'latest.json': [body], 'latest.sig': [OURS.sign(body)]}, TODAY)}")
print("today's manifest a year later, and the computer's clock says 2020")
built = checklist.BUILT
for name, checklist.BUILT in (("first version", datetime.min), ("now", built)):         # it didn't look at the day it was made
    print(f"  {name:16}{offer(check, {'seen': 43, 'floor': 4}, newer, datetime(2020, 1, 1))}")


# ---- a server that plays for time or talks nonsense -------------------------------------
class Trouble(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        path = self.request.recv(4096).split()[1].decode()
        busy = b"HTTP/1.1 503 Busy\r\nContent-Length: 0\r\nRetry-After: "
        try:
            if path == "/headers":
                self.request.sendall(b"HTTP/1.1 200 OK\r\nX-Long: ")
                for _ in itertools.count():
                    self.request.sendall(b"."); time.sleep(1)
            self.request.sendall(busy + {"/two": b"\xb2", "/long": b"9" * 5000}[path] + b"\r\n\r\n")
        except OSError:
            pass                                         # the other side hung up


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = allow_reuse_address = True


class Nonsense(socketserver.BaseRequestHandler):
    """A genuine manifest, and then something else in the place of its signature."""
    instead = b""

    def handle(self) -> None:
        wants_manifest, body = b"latest.json" in self.request.recv(4096), installed["latest.json"][0]
        genuine = b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body)
        self.request.sendall(genuine if wants_manifest else self.instead)


def first_look(url: str) -> str:
    """What the first version of the check would have shown to the user, or let through to the program."""
    try:
        polite.fetch(url, limit=64)
    except OSError as error:
        return f"says: {getattr(error, 'code', '')} {getattr(error, 'reason', error)}"
    except http.client.HTTPException as error:               # it had forgotten that this one is no OSError
        return f"the program that asked dies of a {type(error).__name__}"


def first_wait(retry_after: str) -> int:
    """How the first version read the header."""
    return min(int(retry_after), 24 * polite.HOUR) if retry_after.isdigit() else 0


if len(sys.argv) == 2:                                   # the check, as a process of its own
    polite.fetch(sys.argv[1], limit=16_384)

elif __name__ == "__main__":
    server = Server(("localhost", 0), Trouble)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site = f"http://localhost:{server.server_address[1]}"

    print("Retry-After holds nonsense")
    for path, value in (("/two", "\xb2"), ("/long", "9" * 5000)):
        try:
            print(f"  {'first version':16}waits {first_wait(value)} seconds more")
        except ValueError as error:
            print(f"  {'first version':16}the updater dies of a ValueError: {str(error)[:52]}...")
        print(f"  {'now':16}next look in {polite.look(site + path, failures=0)[3] / 3600:.1f} hours")

    print("the check that only tells the user, after forty days of another answer than the signature")
    other = Server(("127.0.0.1", 0), Nonsense)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    notice.SITE = f"http://127.0.0.1:{other.server_address[1]}"
    for Nonsense.instead in (b"SSH-2.0-OpenSSH_9.6\r\n", b"HTTP/1.1 503 Get your update from evil.example\r\nContent-Length: 0\r\n\r\n"):
        state = {"seen": 43, "floor": 4, "failures": 0, "heard": TODAY.isoformat()}
        print(f"  {'first version':16}{first_look(notice.SITE + '/latest.sig')}")
        print(f"  {'now':16}says: {notice.news(state, TODAY + 40 * DAY)}")
    other.shutdown()

    print("the headers come one byte a second")
    slow = threading.Thread(target=polite.look, args=(site + "/headers", 0), daemon=True)
    slow.start(); slow.join(45)
    print(f"  {'fetch alone':16}{'still waiting after 45 seconds' if slow.is_alive() else 'came back'}")
    began = time.monotonic()
    try:
        subprocess.run([sys.executable, __file__, site + "/headers"], timeout=5, capture_output=True)
    except subprocess.TimeoutExpired:
        print(f"  {'own process':16}stopped after {time.monotonic() - began:.0f} seconds (we gave it 5)")
    server.shutdown()

    print("a paying customer's link is too old when the bucket sees it")
    private.PAGE, private.FRONT_DESK, private.BUCKET = map(private.start, (private.Page, private.FrontDesk, private.Bucket))
    private.LIFETIME = -1
    private.release(44, "2.5.0", security=4)
    try:
        said = private.update({"runs": "2.4.3", "seen": 43, "floor": 4}, "code-17")
    except urllib.error.HTTPError as error:
        said = f"tries again later ({error.code} from the bucket)"
    print(f"  {'now':16}{said}")
