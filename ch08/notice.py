"""The small version: a check that tells the user about a release and opens the download page. It replaces nothing.

Enough for a program that a few hundred people have downloaded. To use it, take polite.py and check() from checklist.py
along, build your own public key and addresses in, and call news() in the background, `wait` seconds after the last time.
The run below plays forty days against a made-up server. Needs the `cryptography` package.
"""
import socketserver, threading, webbrowser
from datetime import datetime, timedelta

from cryptography.exceptions import InvalidSignature

from checklist import DAY, TODAY, Refused, check, publish
from polite import look

VERSION = "2.4.3"
SITE = "https://updates.larkspur.example"                # the address and the page are built in, like the key
PAGE = "https://larkspur.example/download"


def news(state: dict, now: datetime) -> str:
    """What to tell the user, or nothing. Never raises, and never touches the program."""
    found, trouble = [], ""
    for name in ("latest.json", "latest.sig"):
        if not trouble:
            asked = look(f"{SITE}/{name}", state["failures"])
            data, trouble, state["failures"], state["wait"] = asked
            found.append(data)
    try:
        if not trouble:
            manifest = check(state, *found, now)
            state["heard"] = now.isoformat()
            if manifest["version"] != VERSION:
                return f"Larkspur {manifest['version']} is out."
    except (InvalidSignature, Refused, KeyError) as why:
        trouble = str(why) or "bad signature"
    if abs(now - datetime.fromisoformat(state["heard"])) > 30 * DAY:   # or the clock jumped
        return f"No news of updates since {state['heard'][:10]}: {trouble}"
    return ""


def clicked() -> None:
    """The button in the message."""
    webbrowser.open(PAGE)


class Site(socketserver.BaseRequestHandler):
    """A web server that holds one release, or answers everything with a 503."""
    files: dict = {}

    def handle(self) -> None:
        name = self.request.recv(4096).split()[1].decode().strip("/")
        body = b"".join(self.files.get(name, []))
        head = f"HTTP/1.1 {'200 OK' if body else '503 Service Unavailable'}\r\nContent-Length: {len(body)}\r\n\r\n"
        self.request.sendall(head.encode() + body)


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = allow_reuse_address = True


if __name__ == "__main__":
    server = Server(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    SITE = f"http://127.0.0.1:{server.server_address[1]}"
    ours = publish(43, "2.4.3", "1.1", security=4, signed_on=TODAY)
    newer = publish(44, "2.5.0", "1.2", security=4, signed_on=TODAY + 9 * DAY)
    state = {"seen": 43, "floor": 4, "failures": 0, "heard": TODAY.isoformat()}
    for day, what, files in ((1, "nothing new", ours), (9, "2.5.0 is out", newer), (10, "an old manifest again", ours),
                             (11, "the server is down", {}), (40, "still down", {})):
        Site.files = files
        print(f"day {day:2}  {what:23}{news(state, TODAY + timedelta(days=day)) or '(says nothing)'}")
