"""A candidate goes into a package index. Who is given it, although they never asked for a candidate?

Two real tools, npm and pip, each against a tiny index on this machine that already holds 2.4.0 and 2.4.1:
  npm   `latest` names 2.4.1. The candidate sits under the tag `beta`, once as 2.5.0, once as 2.5.0-rc.1
  pip   has no tags. The candidate is one more file in the index, once as 2.5.0, once as 2.5.0rc1
Needs npm and pip. Nothing leaves this machine.
"""
import base64
import hashlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import zipfile
from pathlib import Path

PUBLISHED = ("2.4.0", "2.4.1")
NPM = [shutil.which("npm") or "npm"]
if os.name == "nt":                        # npm is a script for cmd.exe there, and cmd.exe swallows the ^ in ^2.4.0
    NPM = ["node", str(Path(NPM[0]).parent / "node_modules" / "npm" / "bin" / "npm-cli.js")]


def tarball(version):
    body = json.dumps({"name": "larkspur", "version": version}).encode()
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        info = tarfile.TarInfo("package/package.json")
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
    return out.getvalue()


def registry(candidate):
    """Answers the two questions that `npm install` asks: which versions are there, and this file."""
    files = {v: tarball(v) for v in (*PUBLISHED, candidate)}

    class Registry(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.endswith(".tgz"):
                data = files[self.path.rsplit("larkspur-", 1)[1].removesuffix(".tgz")]
            else:
                versions = {v: {"name": "larkspur", "version": v, "dist": {
                    "tarball": f"{url}/larkspur/-/larkspur-{v}.tgz",
                    "integrity": "sha512-" + base64.b64encode(hashlib.sha512(b).digest()).decode()}}
                    for v, b in files.items()}
                data = json.dumps({"name": "larkspur", "versions": versions,
                                   "dist-tags": {"latest": "2.4.1", "beta": candidate}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, url


def npm(candidate, *requests):
    server, url = registry(candidate)
    # drop inherited npm settings, so that only this index can answer
    env = {k: v for k, v in os.environ.items() if not k.lower().startswith("npm_config_")}
    for want in requests:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "package.json").write_text('{"name": "customer", "version": "1.0.0"}')
            subprocess.run([*NPM, "install", want, "--no-audit", "--no-fund",
                            f"--registry={url}/", f"--cache={tmp}/cache"],
                           cwd=tmp, env=env, capture_output=True)
            got = Path(tmp) / "node_modules" / "larkspur" / "package.json"
            version = json.loads(got.read_text())["version"] if got.exists() else "refused, nothing fits"
            print(f"  candidate {candidate:11} npm install {want:17} -> {version}")
    server.shutdown()


def pip(candidate, *requests):
    with tempfile.TemporaryDirectory() as tmp:
        for v in (*PUBLISHED, candidate):
            info = f"larkspur-{v}.dist-info"
            with zipfile.ZipFile(Path(tmp) / f"larkspur-{v}-py3-none-any.whl", "w") as z:
                z.writestr(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: larkspur\nVersion: {v}\n")
                z.writestr(f"{info}/WHEEL",
                           "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
                z.writestr(f"{info}/RECORD", "")
        for n, want in enumerate(requests):
            out = Path(tmp) / f"out{n}"
            subprocess.run([sys.executable, "-m", "pip", "download", "--no-index", "--no-deps",
                            "--disable-pip-version-check", "--find-links", tmp, "-d", str(out), want],
                           capture_output=True)
            got = [p.name.split("-")[1] for p in out.glob("*.whl")] or ["refused, nothing fits"]
            print(f"  candidate {candidate:11} pip install {want:17} -> {got[0]}")


if __name__ == "__main__":
    shown = [*NPM, "--version"], [sys.executable, "-m", "pip", "--version"]
    print("npm", subprocess.run(shown[0], capture_output=True, text=True).stdout.strip())
    for name in ("2.5.0", "2.5.0-rc.1"):
        npm(name, "larkspur", "larkspur@^2.4.0", "larkspur@^2.4.2", "larkspur@beta")
    print(" ".join(subprocess.run(shown[1], capture_output=True, text=True).stdout.split()[:2]))
    for name in ("2.5.0", "2.5.0rc1"):
        pip(name, "larkspur", "larkspur>=2.4", "larkspur~=2.4.0")
