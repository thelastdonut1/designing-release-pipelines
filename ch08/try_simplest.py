"""Publish 2.5.0 on a local web server, then start an installed copy of 2.4.1 twice."""
import json, shutil, subprocess, sys, tempfile, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


with tempfile.TemporaryDirectory() as folder:
    site, installed = Path(folder, "site"), Path(folder, "installed")
    site.mkdir(); installed.mkdir()
    source = (HERE / "larkspur.py").read_text()
    (site / "larkspur-2.5.0.py").write_text(source.replace('"2.4.1"', '"2.5.0"'))
    (site / "latest.json").write_text(json.dumps({"version": "2.5.0", "file": "larkspur-2.5.0.py"}))
    shutil.copy(HERE / "larkspur.py", installed / "larkspur.py")

    server = ThreadingHTTPServer(("localhost", 8421), partial(Quiet, directory=site))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for _ in range(2):
        print("$ python larkspur.py", flush=True)
        subprocess.run([sys.executable, str(installed / "larkspur.py")])
    server.shutdown()
