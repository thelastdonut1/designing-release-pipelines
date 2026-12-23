"""The usual loop for a list in a bucket: read it, add a line, write it back if nobody has changed it, and
start over on any error. One reply is lost on the way. Then the same loop, looking for its own line first.

Usage: python append_loop.py      (standard library only; the bucket is a small server in this program)
"""
import hashlib, http.client, socket, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Bucket(BaseHTTPRequestHandler):
    """One file. A PUT replaces it only if the ETag in `If-Match` is still the file's own."""
    protocol_version = "HTTP/1.1"
    data, lose_a_reply, log = b"", False, []

    def etag(self):
        return '"' + hashlib.md5(Bucket.data).hexdigest() + '"'

    def answer(self, status, body=b""):
        Bucket.log.append(f"{self.command} {status}")
        self.send_response(status)
        self.send_header("ETag", self.etag())
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer(200, Bucket.data)

    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers["If-Match"] != self.etag():
            return self.answer(412)
        Bucket.data = body
        if Bucket.lose_a_reply:
            Bucket.lose_a_reply = False
            Bucket.log.append("PUT 200 (reply lost)")
            self.close_connection = True
            return self.connection.shutdown(socket.SHUT_RDWR)
        self.answer(200)

    def log_message(self, *args):
        pass


def request(port, method, body=None, **headers):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, "/versions.txt", body, headers)
        reply = connection.getresponse()
        return reply.status, reply.headers["ETag"], reply.read()
    finally:
        connection.close()


def append(port, line, look_first):
    for _ in range(5):
        try:
            _, etag, text = request(port, "GET")
            if look_first and line in text.splitlines(keepends=True):
                return                                  # an earlier attempt of ours got through
            status, _, _ = request(port, "PUT", text + line, **{"If-Match": etag})
            if status == 200:
                return
        except (OSError, http.client.HTTPException):
            pass                                        # no answer: start over
    raise SystemExit("gave up after 5 attempts")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Bucket)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for title, look_first in (("the usual loop", False), ("looks for its line first", True)):
        Bucket.data, Bucket.lose_a_reply, Bucket.log = b"2.4.0\n", True, []
        append(server.server_port, b"2.4.1\n", look_first)
        print(f"{title:25} {', '.join(Bucket.log)}")
        print(f"{'in the list':25} {', '.join(Bucket.data.decode().split())}")
