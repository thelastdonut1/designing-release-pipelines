"""Publish 2.4.1 to a small package repository for apt, one write at a time, and let the real apt look after each.

Two ways to do the same work:
  same names     the package, then `Packages` (the list), then `InRelease` (the signed file with the list's hash)
  names by hash  the same, but each list also lies under a name made of its own hash, and the old one stays
At the end comes a customer who has just read the old `InRelease` when all the writes happen, one after the other.
Usage: python apt_repository.py      (Debian or Ubuntu, needs apt-get, dpkg-deb and gpg; no root, no network)
Everything lives in a temporary folder with settings of its own. The machine's own apt isn't touched.
"""
import contextlib, functools, hashlib, itertools, os, subprocess, tempfile, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LIST = "main/binary-amd64/Packages"


class Web(SimpleHTTPRequestHandler):
    """Hands out the files. `meanwhile` is what happens right after somebody has read `InRelease`."""
    lock, meanwhile = threading.Lock(), None

    def do_GET(self):
        with Web.lock:                      # the next request has to wait until it has happened
            super().do_GET()
            if Web.meanwhile and self.path.endswith("InRelease"):
                happens, Web.meanwhile = Web.meanwhile, None
                happens()

    def log_message(self, *args):
        pass


def run(*command, **options):
    return subprocess.run([str(c) for c in command], capture_output=True, text=True, **options)


def package(folder, version):
    """A .deb with one file in it. Return its name and its entry for the list."""
    tree = folder / f"tree-{version}"
    (tree / "DEBIAN").mkdir(parents=True)
    fields = (f"Package: larkspur\nVersion: {version}\nArchitecture: amd64\n"
              "Maintainer: Larkspur <larkspur@example.com>\nDescription: a made-up program\n")
    (tree / "DEBIAN/control").write_text(fields)
    (tree / "larkspur.txt").write_text(f"Larkspur {version}\n")
    deb = folder / f"larkspur_{version}_amd64.deb"
    run("dpkg-deb", "--root-owner-group", "--build", tree, deb, check=True)
    data = deb.read_bytes()
    return deb.name, data, (f"{fields}Filename: pool/{deb.name}\nSize: {len(data)}\n"
                            f"SHA256: {hashlib.sha256(data).hexdigest()}\n\n")


class Repository:
    def __init__(self, temp, by_hash):
        self.temp, self.web, self.by_hash = temp, temp / "web", by_hash
        self.dist, self.entries = self.web / "dists/stable", []
        (self.web / "pool").mkdir(parents=True)
        (self.dist / LIST).parent.mkdir(parents=True)
        self.gpg = ["gpg", "--homedir", temp / "keys", "--batch", "--quiet", "--pinentry-mode", "loopback",
                    "--passphrase", ""]
        (temp / "keys").mkdir(mode=0o700)
        run(*self.gpg, "--quick-gen-key", "larkspur test", "ed25519", "sign", "never", check=True)
        (temp / "key.asc").write_text(run(*self.gpg, "--armor", "--export", check=True).stdout)

    def writes(self, version):
        """The files that change, in the order in which they are written."""
        name, data, entry = package(self.temp, version)
        self.entries.append(entry)
        lists = "".join(self.entries).encode()
        digest = hashlib.sha256(lists).hexdigest()
        yield "the package", self.web / "pool" / name, data
        if self.by_hash:
            yield "the list, by its hash", (self.dist / LIST).parent / "by-hash/SHA256" / digest, lists
        yield "Packages", self.dist / LIST, lists
        release = (f"Origin: larkspur\nSuite: stable\nCodename: stable\nArchitectures: amd64\nComponents: main\n"
                   f"Date: Wed, 23 Dec 2026 0{len(self.entries)}:00:00 UTC\n"
                   + "Acquire-By-Hash: yes\n" * self.by_hash
                   + f"SHA256:\n {digest} {len(lists)} {LIST}\n")
        signed = run(*self.gpg, "--clearsign", input=release, check=True).stdout
        yield "InRelease", self.dist / "InRelease", signed.encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    os.replace(part, path)


def customer(temp, url, number):
    """A machine that has never asked before. What does apt say, and which version would it install?"""
    home = temp / f"customer-{number}"
    for folder in ("etc/apt/sources.list.d", "state/lists/partial", "cache/archives/partial"):
        (home / folder).mkdir(parents=True)
    (home / "status").touch()
    (home / "etc/apt/sources.list").write_text(
        f"deb [arch=amd64 signed-by={temp / 'key.asc'}] {url} stable main\n")
    options = {"Dir": home, "Dir::Etc": home / "etc/apt", "Dir::State": home / "state",
               "Dir::State::status": home / "status", "Dir::Cache": home / "cache", "Acquire::Languages": "none",
               "APT::Architecture": "amd64", "APT::Sandbox::User": "root", "Acquire::Retries": "0",
               "Dir::Bin::Methods": "/usr/lib/apt/methods"}
    settings = [part for name, value in options.items() for part in ("-o", f"{name}={value}")]
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C"}
    update = run("apt-get", *settings, "update", env=env)
    policy = run("apt-cache", *settings, "policy", "larkspur", env=env).stdout
    version = next((line.split()[1] for line in policy.splitlines() if "Candidate" in line), "nothing")
    trouble = [line for line in update.stderr.splitlines() if line.startswith("E:")]
    if trouble:                             # the last sentence of apt's own message, without the address
        return "E: " + trouble[0].split("  ")[-1].split(" [IP")[0]
    return version if update.returncode == 0 else f"exit code {update.returncode}"


@contextlib.contextmanager
def with_2_4_0(by_hash):
    """A repository with 2.4.0 in it, on the web. Gives back the repository and a function that sends a customer."""
    with tempfile.TemporaryDirectory() as folder:
        temp, numbers = Path(folder), itertools.count()
        repository = Repository(temp, by_hash)
        server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Web, directory=repository.web))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for _, path, data in repository.writes("2.4.0"):
            write(path, data)
        yield repository, lambda: customer(temp, f"http://127.0.0.1:{server.server_port}", next(numbers))
        server.shutdown()


def publish(title, by_hash):
    print(title)
    with with_2_4_0(by_hash) as (repository, ask):
        print(f"  {'before':22}{ask()}")
        for name, path, data in repository.writes("2.4.1"):
            write(path, data)
            print(f"  {name:22}{ask()}")
    with with_2_4_0(by_hash) as (repository, ask):
        Web.meanwhile = lambda: [write(path, data) for _, path, data in repository.writes("2.4.1")]
        print(f"  {'caught in the middle':22}{ask()}")


if __name__ == "__main__":
    print(f"{run('apt-get', '--version').stdout.split('(')[0].strip()}. What it finds after each write:")
    publish("the list is replaced", by_hash=False)
    publish("the list also lies under its hash", by_hash=True)
