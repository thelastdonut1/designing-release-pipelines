"""Six servers, five of them in trouble. What does the updater do with each?

python manners.py            the polite updater in polite.py
python manners.py simplest   the simplest updater, larkspur.py, against two of them
"""
import itertools, random, shutil, socketserver, subprocess, sys, tempfile, threading, time
from pathlib import Path

import polite

HERE = Path(__file__).resolve().parent


class Trouble(socketserver.BaseRequestHandler):
    """Behaves as badly as the path in the request asks for."""

    def handle(self) -> None:
        path = self.request.recv(4096).split()[1].decode()
        say = self.request.sendall
        try:
            if path == "/drips":
                say(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n")
                while True:
                    say(b"."); time.sleep(1)
            elif path == "/endless":
                say(b"HTTP/1.1 200 OK\r\n\r\n")
                for block in itertools.repeat(b"." * 65536):
                    say(block)
            elif path == "/busy":
                say(b"HTTP/1.1 503 Service Unavailable\r\nRetry-After: 7200\r\nContent-Length: 0\r\n\r\n")
            elif path == "/well":
                say(b'HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\n{"version": "2.5.0"}')
            else:
                time.sleep(120)                          # says nothing at all
        except OSError:
            pass                                         # the other side hung up


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = allow_reuse_address = True


def serve(port: int) -> Server:
    server = Server(("127.0.0.1", port), Trouble)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def simplest() -> None:
    with tempfile.TemporaryDirectory() as folder:
        program = shutil.copy(HERE / "larkspur.py", folder)
        for state in ("is down", "says nothing"):
            server = serve(8421) if state == "says nothing" else None
            print(f"the server {state}")
            try:
                done = subprocess.run([sys.executable, program], capture_output=True, text=True, timeout=60)
                print(f"  {done.stdout.strip()}\n  {done.stderr.strip().splitlines()[-1]}\n  exit code {done.returncode}")
            except subprocess.TimeoutExpired as still:
                said = still.stdout if isinstance(still.stdout, str) else still.stdout.decode()     # text on Windows
                print(f"  {said.strip()}\n  still waiting after {still.timeout} seconds")
            if server:
                server.shutdown()


def politely() -> None:
    random.seed(8)
    server = serve(0)
    port = server.server_address[1]
    cases = [("answers", port, "/well"), ("is down", 1, "/"), ("says nothing", port, "/silent"),
             ("drips, a byte a second", port, "/drips"), ("never stops sending", port, "/endless"),
             ("is busy, try in 2 hours", port, "/busy")]
    print(f"{'the server':26}{'took':>7}   {'outcome':34}next look in")
    for name, number, path in cases:
        began = time.monotonic()
        data, trouble, failures, wait = polite.look(f"http://127.0.0.1:{number}{path}", failures=0)
        outcome = f"{len(data)} bytes" if data else trouble
        print(f"{name:26}{time.monotonic() - began:5.1f} s   {outcome:33} {wait / 3600:.1f} hours", flush=True)
    server.shutdown()


if __name__ == "__main__":
    simplest() if sys.argv[1:] == ["simplest"] else politely()
