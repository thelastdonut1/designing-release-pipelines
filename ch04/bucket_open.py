"""Step 1: a bucket that stores anything from anyone. Everything lives in memory."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

OBJECTS = {}                                     # name -> bytes


def allowed(method, name, link):
    return True


class Bucket(BaseHTTPRequestHandler):
    def do_PUT(self):
        name, link = self.target()
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if not allowed("PUT", name, link):
            return self.reply(403, b"AccessDenied")
        OBJECTS[name] = body
        self.reply(200, b"OK")

    def do_GET(self):
        name, link = self.target()
        if not allowed("GET", name, link):
            return self.reply(403, b"AccessDenied")
        if name not in OBJECTS:
            return self.reply(404, b"NoSuchKey")
        self.reply(200, OBJECTS[name])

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
