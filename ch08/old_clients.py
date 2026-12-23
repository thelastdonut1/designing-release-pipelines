"""Before the manifest goes live: let every version still in use update itself to the candidate.

The old programs are the ones that were shipped, never edited. A setting tells them where to look.
"""
import json, os, subprocess, sys, tempfile, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROGRAM = '''import json, os, subprocess, sys, urllib.request
from pathlib import Path
VERSION = "{version}"
SITE = os.environ.get("LARKSPUR_SITE", "https://updates.larkspur.example")

def fetch(name):
    return urllib.request.urlopen(f"{{SITE}}/{{name}}", timeout=10).read()

latest = json.loads(fetch("latest.json"))
if latest["version"] != VERSION:
    Path(__file__).write_bytes(fetch({file}))
    sys.exit(subprocess.run([sys.executable, __file__]).returncode)
print("now runs", VERSION)
'''
SHIPPED = {"2.3.0": PROGRAM.format(version="2.3.0", file='latest["file"]'),
           "2.4.1": PROGRAM.format(version="2.4.1", file='latest.get("url") or latest["file"]')}
CANDIDATE = PROGRAM.format(version="2.6.0", file='latest["url"]')


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def gate(manifest: dict) -> None:
    print(json.dumps(manifest))
    passed = True
    with tempfile.TemporaryDirectory() as folder:
        site = Path(folder, "site"); site.mkdir()
        (site / "latest.json").write_text(json.dumps(manifest))
        (site / "larkspur-2.6.0.py").write_text(CANDIDATE)
        server = ThreadingHTTPServer(("localhost", 0), partial(Quiet, directory=site))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = {"LARKSPUR_SITE": f"http://localhost:{server.server_address[1]}"}
        for version, program in SHIPPED.items():
            installed = Path(folder, f"larkspur-{version}.py")
            installed.write_text(program)
            done = subprocess.run([sys.executable, installed], env={**os.environ, **address}, capture_output=True, text=True)
            said = (done.stdout or done.stderr).strip().splitlines()[-1]
            passed &= said == "now runs 2.6.0"
            print(f"  installed {version}: {said}")
        server.shutdown()
    print("  gate:", "open" if passed else "CLOSED, latest.json stays as it is")


gate({"version": "2.6.0", "url": "larkspur-2.6.0.py"})
gate({"version": "2.6.0", "url": "larkspur-2.6.0.py", "file": "larkspur-2.6.0.py"})
