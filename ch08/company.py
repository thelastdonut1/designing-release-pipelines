"""The same update check, inside a company: a proxy that wants a password, and HTTPS that is opened and signed again.

    pip install cryptography          (and requests, for the last line)
    python company.py

Everything runs on this machine. The proxy, the update server and the company's certificate authority are made up. An
environment variable, SSL_CERT_FILE, stands in for the system's certificate store, and others for its proxy settings.
"""
import base64, os, select, socket, socketserver, ssl, subprocess, sys, tempfile, threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

OURS = ("SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")
REPLY = b'HTTP/1.1 200 OK\r\nContent-Length: 20\r\nConnection: close\r\n\r\n{"version": "2.5.0"}'
NOT_YOU = b"HTTP/1.1 407 Proxy Authentication Required\r\nProxy-Authenticate: Basic\r\nContent-Length: 0\r\n\r\n"


def certificates(folder: Path) -> tuple[Path, Path]:
    """The company's authority, and the certificate that it makes for our update server."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    company = "The company's own authority"
    keys = {name: ec.generate_private_key(ec.SECP256R1()) for name in (company, "localhost")}
    now, day = datetime.now(timezone.utc), timedelta(days=1)

    def title(name: str) -> x509.Name:
        return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])

    def make(name: str) -> bytes:
        public, first = keys[name].public_key(), name == company
        usage = x509.KeyUsage(True, False, False, False, False, first, first, False, False)
        paper = (x509.CertificateBuilder().subject_name(title(name)).issuer_name(title(company)).public_key(public)
                 .serial_number(x509.random_serial_number()).not_valid_before(now - day).not_valid_after(now + 30 * day))
        for extension, critical in (
                (x509.BasicConstraints(first, None), True), (usage, True),
                (x509.SubjectAlternativeName([x509.DNSName("localhost")]), False),
                (x509.SubjectKeyIdentifier.from_public_key(public), False),
                (x509.AuthorityKeyIdentifier.from_issuer_public_key(keys[company].public_key()), False)):
            paper = paper.add_extension(extension, critical)
        return paper.sign(keys[company], hashes.SHA256()).public_bytes(serialization.Encoding.PEM)

    authority, server = folder / "company.pem", folder / "server.pem"
    authority.write_bytes(make(company))
    server.write_bytes(make("localhost") + keys["localhost"].private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return authority, server


class Updates(socketserver.BaseRequestHandler):
    """The update server. With papers it speaks HTTPS."""
    papers = None

    def handle(self) -> None:
        try:
            line = self.papers.wrap_socket(self.request, server_side=True) if self.papers else self.request
            line.recv(4096)
            line.sendall(REPLY)
        except OSError:
            pass                                         # the other side didn't like our certificate


class Proxy(socketserver.BaseRequestHandler):
    """Lets nobody out without a name and a password."""

    def handle(self) -> None:
        request = self.request.recv(4096)
        if base64.b64encode(b"ann:s3cret") not in request:
            return self.request.sendall(NOT_YOU)
        address = request.split()[1].removeprefix(b"http://").split(b"/")[0].decode()
        with socket.create_connection(address.rsplit(":", 1)) as outside:
            outside.sendall(request)
            while select.select([outside], [], [], 5)[0] and (data := outside.recv(4096)):
                self.request.sendall(data)


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = allow_reuse_address = True


def serve(handler: type) -> int:
    server = Server(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def ask(what: str, url: str, client="ours", **settings: str) -> None:
    """Each check is a process of its own, as in a real updater."""
    clean = {name: value for name, value in os.environ.items() if not name.lower().endswith("_proxy") and name not in OURS}
    done = subprocess.run([sys.executable, __file__, client, url], env={**clean, **settings}, capture_output=True, text=True)
    print(f"{what:55}{(done.stdout or done.stderr).strip().splitlines()[-1]}", flush=True)


def shorten(trouble: str) -> str:
    return "certificate verify failed" if "certificate verify failed" in trouble else trouble


if sys.argv[1:2] == ["ours"]:
    from polite import look
    body, trouble, *_ = look(sys.argv[2], failures=0)
    print(f"{len(body)} bytes" if body else shorten(trouble))

elif sys.argv[1:2] == ["requests"]:
    try:
        import requests
        print(len(requests.get(sys.argv[2], timeout=10).content), "bytes")
    except ImportError:
        print("(not installed)")
    except OSError as error:
        print(shorten(str(error)))

elif __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        authority, server = certificates(Path(folder))
        papers = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        papers.load_cert_chain(server)
        proxy = serve(Proxy)
        plain = f"http://127.0.0.1:{serve(Updates)}/latest.json"
        secure = f"https://localhost:{serve(type('SecureUpdates', (Updates,), {'papers': papers}))}/latest.json"
        store = str(authority)
        ask("the proxy wants a password", plain, http_proxy=f"http://127.0.0.1:{proxy}")
        ask("the same, and we have it", plain, http_proxy=f"http://ann:s3cret@127.0.0.1:{proxy}")
        ask("HTTPS signed again, the system knows the company", secure, SSL_CERT_FILE=store)
        ask("the same, the system doesn't know it", secure)
        ask("the system knows it, but the requests library asks", secure, client="requests", SSL_CERT_FILE=store)
