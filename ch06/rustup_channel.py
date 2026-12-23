"""Move a real channel pointer under a real client: rustup, pointed at a fake server on this machine.

The "toolchain" is one small script. Nothing outside the temporary folder is touched, because
rustup is given its own RUSTUP_HOME and CARGO_HOME. Needs rustup and rustc on the PATH.
"""
import functools
import hashlib
import http.server
import io
import os
import re
import subprocess
import tarfile
import tempfile
import threading
from pathlib import Path

WIN = os.name == "nt"
HOST = re.search(r"host: (\S+)", subprocess.run(["rustc", "-vV"], capture_output=True,
                                               text=True).stdout).group(1)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def program(version):
    """The whole toolchain: something that answers `rustc --version`. Windows can't start a script, so there we compile one."""
    if not WIN:
        return f"#!/bin/sh\necho rustc {version}\n".encode()
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "fake.rs").write_text(f'fn main() {{ println!("rustc {version}"); }}\n')
        subprocess.run(["rustc", "fake.rs"], cwd=tmp, check=True)
        return (Path(tmp) / "fake.exe").read_bytes()


def package(version):
    """A tarball in the layout rustup expects, holding one file: bin/rustc."""
    top = f"rustc-{version}-{HOST}"
    exe = "rustc.exe" if WIN else "rustc"
    files = {
        "rust-installer-version": b"3\n",
        "components": b"rustc\n",
        "rustc/manifest.in": f"file:bin/{exe}\n".encode(),
        f"rustc/bin/{exe}": program(version),
    }
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(f"{top}/{name}")
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server:
    """static.rust-lang.org in miniature: dated folders that never change, one pointer that does."""

    def __init__(self, root):
        self.dist = root / "dist"
        self.dist.mkdir(parents=True)
        handler = functools.partial(Quiet, directory=str(root))
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}"

    def publish(self, version, date):
        """Write the release under its date, once. Return the channel manifest that describes it."""
        folder = self.dist / date
        folder.mkdir()
        data = package(version)
        name = f"rustc-{version}-{HOST}.tar.gz"
        (folder / name).write_bytes(data)
        file = (f'available = true\nurl = "{self.url}/dist/{date}/{name}"\n'
                f'hash = "{sha256(data)}"\n')
        return (f'manifest-version = "2"\ndate = "{date}"\n'
                f'[pkg.rust]\nversion = "{version}"\n[pkg.rust.target.{HOST}]\n{file}'
                f'[[pkg.rust.target.{HOST}.components]]\npkg = "rustc"\ntarget = "{HOST}"\n'
                f'[pkg.rustc]\nversion = "{version}"\n[pkg.rustc.target.{HOST}]\n{file}'
                f'[profiles]\nminimal = ["rustc"]\ndefault = ["rustc"]\ncomplete = ["rustc"]\n')

    def point(self, manifest, files=("manifest", "hash")):
        """Move the pointer. For rustup it is two files, so it takes two writes."""
        if "manifest" in files:
            (self.dist / "channel-rust-stable.toml").write_text(manifest, newline="\n")
        if "hash" in files:
            line = f"{sha256(manifest.encode())}  channel-rust-stable.toml\n"
            (self.dist / "channel-rust-stable.toml.sha256").write_text(line, newline="\n")


class Customer:
    def __init__(self, home, server):
        self.home, self.server = home, server
        self.env = {**os.environ, "RUSTUP_HOME": str(home / "rustup"),
                    "CARGO_HOME": str(home / "cargo"), "RUSTUP_DIST_SERVER": server.url,
                    "RUSTUP_UPDATE_ROOT": f"{server.url}/rustup", "RUSTUP_TERM_COLOR": "never"}
        self.env.pop("RUSTUP_TOOLCHAIN", None)

    def rustup(self, *args):
        r = subprocess.run(["rustup", *args], env=self.env, capture_output=True, text=True)
        text = (r.stdout + r.stderr).replace(self.server.url, "http://localhost")
        return re.sub(rf"-{re.escape(HOST)}", "", text)

    def install(self):
        return self.rustup("toolchain", "install", "stable", "--profile", "minimal",
                           "--no-self-update")

    def update(self):
        return self.rustup("update", "stable", "--no-self-update")


def result(text):
    return next((s.strip() for s in text.splitlines()
                 if re.search(r"^\s*stable (unchanged|updated|installed)|^error", s)), text)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        server = Server(Path(tmp) / "web")
        a = server.publish("1.1.0", "2026-01-15")
        b = server.publish("1.2.0", "2026-02-26")
        c = server.publish("1.2.1", "2026-03-05")
        one = Customer(Path(tmp) / "one", server)

        print(one.rustup("--version").splitlines()[0])
        server.point(a)
        print("pointer at 1.1.0      ", result(one.install()))
        server.point(b)
        print("pointer at 1.2.0      ", result(one.update()))
        server.point(a)
        print("pointer back at 1.1.0 ", result(one.update()))

        print("\nhalf moved: the new hash is up, the old manifest is still there")
        server.point(c, files=["hash"])
        print(one.update().strip())

        print("\nhalf moved the other way: a new customer installs")
        server.point(a)
        server.point(c, files=["manifest"])
        print(Customer(Path(tmp) / "two", server).install().strip())

        print("\nrustup's pointer to itself, moved to an older version")
        server.point(a)
        (Path(tmp) / "web" / "rustup").mkdir()
        (Path(tmp) / "web" / "rustup" / "release-stable.toml").write_text(
            "schema-version = '1'\nversion = '1.28.0'\n")
        print(one.rustup("check").strip())
        server.http.shutdown()


if __name__ == "__main__":
    main()
