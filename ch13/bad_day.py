"""Rehearse a bad day: a registry that misbehaves, with one port for each fault.

    python bad_day.py              every fault, against a plain upload step and a careful one
    python bad_day.py --serve      only start the servers and print their addresses, to try a script of your own

The first upload to a port meets that port's fault. After that the port behaves, because most faults pass.
The two steps send the same file:

    plain      waits up to five seconds for the server and believes what it hears
    careful    looks, sends only if it has to, looks again, and allows five seconds for each exchange as a whole

Nothing leaves this machine. Standard library only.
"""
import hashlib, http.client, socket, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAULTS = {
    "none": "works",
    "refuses": "refuses",
    "silent": "says nothing",
    "trickles": "sends one byte a second",
    "wrong": "answers with a web page",
    "reply lost": "drops the reply",
}
LIMIT, PATIENCE = 5, 30        # seconds: what each step allows, and how long we watch a step that doesn't end


class Registry(BaseHTTPRequestHandler):
    """Takes each file name once, and gives the file back to whoever asks."""

    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        fault, self.server.fault = self.server.fault, "none"   # only the first upload meets it
        if fault == "refuses":
            return self.answer(403, "this token has expired")
        if fault == "wrong":                                   # something else answers instead
            return self.answer(200, "<html>Please sign in to continue</html>")
        if fault == "silent":
            return time.sleep(3600)
        if self.path in self.server.files:
            return self.answer(409, "this name is taken")
        self.server.files[self.path] = body                    # from here on, the work is done
        if fault == "reply lost":
            return                                             # hang up without a word
        if fault == "trickles":
            for byte in b"HTTP/1.1 201 Created\r\nX-Padding: " + b"." * 3600:
                self.wfile.write(bytes([byte]))
                time.sleep(1)
        self.answer(201, "created")

    def do_GET(self):
        file = self.server.files.get(self.path)
        self.answer(404, "no such file") if file is None else self.answer(200, file)

    def answer(self, status, body):
        body = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args): pass


class Quiet(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, address): pass               # callers hang up on us; that is the point


def start(fault):
    server = Quiet(("127.0.0.1", 0), Registry)
    server.fault, server.files = fault, {}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/larkspur-2.4.1.zip"


def plain(url, data):
    """The step as most scripts have it: send the file and believe the answer."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, method="PUT"), timeout=LIMIT):
            return "published"
    except OSError:                  # a refusal, a timeout and a broken connection are all OSErrors here
        return "failed"


class Unknown(Exception): "No clear answer. Whether it happened has to be found out."


def exchange(method, url, data=None):
    """One request and its whole answer, or Unknown after LIMIT seconds, however busy the line looks."""
    where, end = urllib.parse.urlsplit(url), time.monotonic() + LIMIT
    line = http.client.HTTPConnection(where.netloc, timeout=LIMIT)
    try:
        line.connect()                                         # the time this takes counts too
        alarm = threading.Timer(end - time.monotonic(), line.sock.shutdown, [socket.SHUT_RDWR])
        alarm.start()
        try:
            line.request(method, where.path, data)
            reply = line.getresponse()
            answer = reply.status, reply.read()
        finally:
            alarm.cancel()
        if time.monotonic() > end:                             # the alarm may have cut the answer short
            raise Unknown("out of time")
        return answer
    except (OSError, http.client.HTTPException) as error:
        raise Unknown(error)
    finally:
        line.close()


def is_there(url, data):
    status, body = exchange("GET", url)
    return status == 200 and hashlib.sha256(body).digest() == hashlib.sha256(data).digest()


def careful(url, data, tries=4):
    """Look, act only if needed, look again. What the server says about the upload decides nothing but a no."""
    for attempt in range(tries):
        try:
            if is_there(url, data):
                return "published"
            status, _ = exchange("PUT", url, data)
            if status in (401, 403, 409):
                return "published" if is_there(url, data) else "refused"
        except Unknown:
            time.sleep(2 ** attempt / 2)
    return "published" if is_there(url, data) else "failed"


def watch(step, url, data):
    """(what the step says, seconds). A step that is still running after PATIENCE seconds is left alone."""
    said = []
    worker = threading.Thread(target=lambda: said.append(step(url, data)), daemon=True)
    begin = time.monotonic()
    worker.start()
    worker.join(PATIENCE)
    return (said or ["still waiting"])[0], time.monotonic() - begin


if __name__ == "__main__":
    if "--serve" in sys.argv:
        for fault, words in FAULTS.items():
            print(f"{start(fault)[1]}   {words}")
        print("Stop with Ctrl-C.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            sys.exit()
    data = b"larkspur 2.4.1, the one build we made"
    print(f"{'the registry':<26}{'plain step says':<16}{'':>5}  {'file there?':<14}{'careful step says':<18}")
    for fault, words in FAULTS.items():
        row = f"{words:<26}"
        for step in (plain, careful):
            server, url = start(fault)
            verdict, seconds = watch(step, url, data)
            there = server.files.get("/larkspur-2.4.1.zip") == data
            if step is plain:
                row += f"{verdict:<16}{seconds:>3.0f} s  {'yes' if there else 'no':<14}"
            else:
                assert (verdict == "published") == there, "the careful step got it wrong"
                row += f"{verdict:<18}{seconds:>3.0f} s"
        print(row, flush=True)
