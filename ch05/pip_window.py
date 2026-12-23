"""What does the real pip do with a release that is half there?

A made-up library, larkspur-lib. Version 2.4.0 is complete. Of 2.4.1 only some files have arrived.
Usage: python pip_window.py
"""
import http.server, io, re, subprocess, sys, tarfile, tempfile, threading, zipfile
from pathlib import Path


def wheel(folder, version, tag):
    path = folder / f"larkspur_lib-{version}-{tag}.whl"
    info = f"larkspur_lib-{version}.dist-info"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("larkspur_lib.py", f"version = '{version}'\n")
        z.writestr(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: larkspur-lib\nVersion: {version}\n")
        z.writestr(f"{info}/WHEEL", f"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: {tag}\n")
        z.writestr(f"{info}/RECORD", "")


def source(folder, version):
    """A source archive that needs a compiler this machine doesn't have."""
    files = {"PKG-INFO": f"Metadata-Version: 2.1\nName: larkspur-lib\nVersion: {version}\n",
             "pyproject.toml": "[build-system]\nrequires = []\nbuild-backend = 'build_me'\n"
                               "backend-path = ['.']\n",
             "build_me.py": "raise SystemExit('error: no C compiler found')\n"}
    with tarfile.open(folder / f"larkspur_lib-{version}.tar.gz", "w:gz") as archive:
        for name, text in files.items():
            entry = tarfile.TarInfo(f"larkspur_lib-{version}/{name}")
            entry.size = len(text.encode())
            archive.addfile(entry, io.BytesIO(text.encode()))


def pip_says(folder):
    """Serve the folder as a package index and ask pip for the newest version."""
    names = sorted(p.name for p in folder.iterdir())
    page = "".join(f'<a href="/files/{n}">{n}</a>' for n in names).encode()

    class Index(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = page if self.path.startswith("/simple/") else (folder / self.path[7:]).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Index)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as out:
        run = subprocess.run(
            [sys.executable, "-m", "pip", "--isolated", "download", "--no-deps", "--no-cache-dir",
             "--disable-pip-version-check", "-d", out, "larkspur-lib",
             "--index-url", f"http://127.0.0.1:{server.server_port}/simple/"],
            capture_output=True, text=True, env={"PATH": "", "NO_PROXY": "127.0.0.1", "HOME": out,
                                                 "SYSTEMROOT": "C:\\Windows"})
        got = [p.name for p in Path(out).iterdir() if "larkspur" in p.name]
    server.shutdown()
    if got:
        return re.search(r"-(\d[\d.]*\d)-", got[0])[1]
    return ("tries to build 2.4.1 from source, and fails" if "2.4.1.tar.gz" in run.stdout
            else run.stderr[-300:])


MINE, OTHER = "py3-none-any", "cp313-cp313-win_arm64"       # a wheel for us, a wheel for someone else

if __name__ == "__main__":
    print(subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True,
                         text=True).stdout.split(" from")[0] + ". What has arrived of 2.4.1, and what you get:")
    for label, arrived in (("nothing yet", ()),
                           ("a wheel for another platform", ("other",)),
                           ("that, and the source archive", ("other", "source")),
                           ("a wheel for this platform too", ("other", "source", "mine"))):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            wheel(folder, "2.4.0", MINE)
            if "other" in arrived:
                wheel(folder, "2.4.1", OTHER)
            if "mine" in arrived:
                wheel(folder, "2.4.1", MINE)
            if "source" in arrived:
                source(folder, "2.4.1")
            print(f"  {label:31} pip: {pip_says(folder)}")
