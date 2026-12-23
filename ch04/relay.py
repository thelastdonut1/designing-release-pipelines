"""Stands between a client and an S3 server on this machine, writes down every request and can lose replies."""
import http.client, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Relay(ThreadingHTTPServer):
    """`lose(method, path, nth)` says whether the nth answer to this request gets lost on its way back."""
    daemon_threads = True

    def __init__(self, port, lose=lambda method, path, nth: False):
        self.upstream, self.lose, self.seen, self.count = port, lose, [], {}
        super().__init__(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def body(self):
        if self.headers.get("Transfer-Encoding", "").lower() != "chunked":
            return self.rfile.read(int(self.headers.get("Content-Length") or 0))
        parts, size = [], 1
        while size:
            line = self.rfile.readline()
            size = int(line.split(b";")[0], 16)
            parts += [line, self.rfile.read(size + 2)]
        return b"".join(parts)

    def pass_on(self):
        body, relay = self.body(), self.server
        there = http.client.HTTPConnection("127.0.0.1", relay.upstream, timeout=60)
        there.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
        for name, value in self.headers.items():
            if name.lower() not in ("connection", "expect"):
                there.putheader(name, value)
        there.endheaders(body or None)
        answer = there.getresponse()
        data, this = answer.read(), (self.command, self.path)
        relay.count[this] = relay.count.get(this, 0) + 1
        lost = relay.lose(*this, relay.count[this])
        relay.seen.append((*this, dict(self.headers.items()), answer.status, lost))
        if lost:                                 # the server has done its work, and the client never hears of it
            self.close_connection = True
            return self.connection.close()
        self.send_response(answer.status)
        length = answer.getheader("Content-Length") if self.command == "HEAD" else None
        for name, value in answer.getheaders():
            if name.lower() not in ("transfer-encoding", "connection", "content-length", "server", "date"):
                self.send_header(name, value)
        self.send_header("Content-Length", length or str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_GET = do_HEAD = do_PUT = do_POST = do_DELETE = pass_on

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (OSError, ValueError):            # the connection we have just closed
            self.close_connection = True

    def log_message(self, *args):
        pass
