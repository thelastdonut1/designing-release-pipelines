"""Which pointer does `npm publish` move when you publish a fix for an old line?

A tiny registry that accepts a publish, stores the versions and tags it is sent, and prints what
the real npm client asked for. Nothing leaves this machine. Needs npm on the PATH.
"""
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.parse
from pathlib import Path

DB = {}                                    # package name -> registry document


class Registry(http.server.BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        name = urllib.parse.unquote(self.path.strip("/").split("?")[0])
        self.reply(200, DB[name]) if name in DB else self.reply(404, {"error": "not found"})

    def do_PUT(self):
        doc = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        have = DB.setdefault(doc["name"], {"name": doc["name"], "versions": {}, "dist-tags": {}})
        have["versions"].update(doc["versions"])
        have["dist-tags"].update(doc["dist-tags"])       # the client says which tags to move
        self.reply(201, {"ok": True})

    def log_message(self, *args):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_address[1]}"
    npm = shutil.which("npm")
    with tempfile.TemporaryDirectory() as tmp:
        rc = Path(tmp) / "npmrc"
        rc.write_text(f"registry=http://{host}/\n//{host}/:_authToken=practice\n"
                      "update-notifier=false\naudit=false\n")
        # Settings inherited from the shell could name the real registry, so drop them all, and pass
        # ours as flags, which npm puts before any setting from a file or the environment.
        env = {k: v for k, v in os.environ.items() if not k.lower().startswith("npm_config_")}
        ours = [f"--registry=http://{host}/", f"--userconfig={rc}", f"--cache={tmp}/cache",
                "--provenance=false"]

        def publish(version, *flags):
            pkg = Path(tmp) / version
            pkg.mkdir()
            (pkg / "package.json").write_text(json.dumps({"name": "larkspur", "version": version}))
            r = subprocess.run([npm, "publish", *flags, *ours], cwd=pkg, env=env,
                               capture_output=True, text=True)
            tags = DB.get("larkspur", {}).get("dist-tags", {})
            print(f"npm publish {' '.join(flags):14} {version:12} tags now {json.dumps(tags)}")
            for line in r.stderr.splitlines():
                if r.returncode and line.startswith("npm error") and "log of this run" not in line:
                    print("   ", line)

        v = subprocess.run([npm, "--version"], capture_output=True, text=True).stdout.strip()
        print("npm", v)
        publish("1.9.0")
        publish("2.0.0-beta.1", "--tag", "beta")
        publish("2.0.0")
        publish("1.9.1")                                # a fix for people still on 1.x
        publish("1.9.2", "--tag", "v1-line")
    server.shutdown()


if __name__ == "__main__":
    main()
