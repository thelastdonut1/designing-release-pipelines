"""Helpers: run a bucket on a free port and talk to it, politely or with raw text."""
import contextlib, http.client, socket, threading
from http.server import ThreadingHTTPServer


@contextlib.contextmanager
def running(handler):
    class Quiet(handler):
        def log_message(self, *args):
            pass
    class Roomy(ThreadingHTTPServer):
        request_queue_size = 64                  # the default, 5, drops callers in a burst
    server = Roomy(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


def raw(port, text):
    """Send exactly these bytes, close our half, and return everything that comes back."""
    with socket.create_connection(("127.0.0.1", port)) as s:
        s.sendall(text)
        s.shutdown(socket.SHUT_WR)
        return b"".join(iter(lambda: s.recv(65536), b""))


def call(port, method, path, body=None, **headers):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request(method, path, body, {k.replace("_", "-"): v for k, v in headers.items()})
    r = c.getresponse()
    out = r.status, r.read()
    c.close()
    return out
