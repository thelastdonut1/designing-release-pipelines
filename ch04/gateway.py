"""Starts what the recipe needs, all on this machine: the Versity S3 gateway (github.com/versity/versitygw), which acts on
roles and policies, its identity service, and a stand-in for the service at GitHub that signs identity tokens."""
import base64, contextlib, json, os, subprocess, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

GITHUB = "https://token.actions.githubusercontent.com"
KEY = rsa.generate_private_key(65537, 2048)
b64 = lambda data: base64.urlsafe_b64encode(data).rstrip(b"=").decode()
number = lambda n: b64(n.to_bytes((n.bit_length() + 7) // 8, "big"))


def identity_token(subject, ref="refs/heads/main", audience="sts.amazonaws.com", key=KEY):
    """What a job gets from GitHub, with the few fields that Amazon's rule looks at."""
    now = int(time.time())
    claims = {"iss": GITHUB, "aud": audience, "sub": subject, "ref": ref, "iat": now, "nbf": now - 5, "exp": now + 300}
    text = ".".join(b64(json.dumps(part).encode()) for part in ({"alg": "RS256", "typ": "JWT", "kid": "1"}, claims))
    return f"{text}.{b64(key.sign(text.encode(), padding.PKCS1v15(), hashes.SHA256()))}"


class Issuer(BaseHTTPRequestHandler):
    """Publishes the public half of KEY the way GitHub does, so that the signature can be checked."""

    def do_GET(self):
        public = KEY.public_key().public_numbers()
        keys = {"keys": [{"kty": "RSA", "alg": "RS256", "use": "sig", "kid": "1", "n": number(public.n), "e": number(public.e)}]}
        address = f"http://127.0.0.1:{self.server.server_address[1]}/keys"
        body = json.dumps(keys if self.path == "/keys" else {"issuer": GITHUB, "jwks_uri": address}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def running(binary, s3=46501, identity=46502, region="us-east-2"):
    """Yields the two ports. The owner's key is "owner" with the secret "ownersecret"."""
    issuer = ThreadingHTTPServer(("127.0.0.1", 0), Issuer)
    threading.Thread(target=issuer.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if not k.upper().endswith("_PROXY")}
    with tempfile.TemporaryDirectory(prefix="gw") as home:
        names, files, versions, socket = (str(Path(home, name)) for name in ("identity", "s3", "versions", "private.sock"))
        for folder in (names, files, versions):
            os.mkdir(folder)
        owner = ["-a", "owner", "-s", "ownersecret", "-r", region, "--health", "/healthz"]
        start = lambda port, *rest: subprocess.Popen([binary, "-p", f"127.0.0.1:{port}", *owner, *rest], env=env, cwd=home,
                                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        document = f"{GITHUB}=http://127.0.0.1:{issuer.server_address[1]}/.well-known/openid-configuration"
        programs = [start(identity, "iam", "--dir", names, "--private-ports", socket,
                          "--oidc-allow-insecure-transport", "--oidc-discovery-url", document)]
        try:
            wait(identity)
            programs.append(start(s3, "--iam-cache-disable", "--iam-standalone-endpoint", socket,
                                  "posix", "--versioning-dir", versions, files))
            wait(s3)
            yield s3, identity
        finally:
            for program in programs:
                program.terminate()
            for program in programs:
                program.wait()
            issuer.shutdown()


def wait(port):
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        with contextlib.suppress(OSError):
            return ask.open(f"http://127.0.0.1:{port}/healthz").close()
        time.sleep(0.25)
    raise TimeoutError(f"nothing answers on port {port}")
