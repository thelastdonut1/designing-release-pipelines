"""Publish a second version to a small package repository for dnf, and let the real dnf come at the wrong moment.

First a customer who has just read the old `repomd.xml` when createrepo_c makes the lists again in the folder that
is on the web. Then a repository whose `repomd.xml` is signed, with one customer after each write.
Usage: python dnf_repository.py OLD.rpm NEW.rpm      (Linux with dnf, createrepo_c and gpg; no root, no network)
Any two versions of a package will do, for instance GitHub CLI's from its release page. Everything lives in a
temporary folder with settings of its own.
"""
import functools, itertools, os, re, shutil, subprocess, sys, tempfile, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Web(SimpleHTTPRequestHandler):
    """Hands out the files. `meanwhile` is what happens right after somebody has read `repomd.xml`."""
    lock, meanwhile = threading.Lock(), None

    def do_GET(self):
        with Web.lock:
            super().do_GET()
            if Web.meanwhile and self.path.endswith("repomd.xml"):
                happens, Web.meanwhile = Web.meanwhile, None
                happens()

    def log_message(self, *args):
        pass


def run(*command, **options):
    return subprocess.run([str(c) for c in command], capture_output=True, text=True, **options)


def release(folder, package, *options):
    """Put the package in and make the lists. It is what a release job would do in its own copy of the repository."""
    shutil.copy(package, folder)
    run("createrepo_c", *options, folder, check=True)


def customer(temp, url, number, name, key=None):
    """A machine that has never asked before. Which version of the package does dnf offer it?"""
    home = temp / f"customer-{number}"
    (home / "root").mkdir(parents=True)
    (home / "ours.repo").write_text(f"[ours]\nname=ours\nbaseurl={url}\ngpgcheck=0\nrepo_gpgcheck={int(bool(key))}\n"
                                    + (f"gpgkey=file://{key}\n" if key else ""))
    (home / "dnf.conf").write_text(f"[main]\nplugins=0\nretries=1\nreposdir={home}\ncachedir={home}/cache\n"
                                   f"persistdir={home}/persist\nlogdir={home}/log\n")
    asked = run("dnf", "-c", home / "dnf.conf", "--installroot", home / "root", "--releasever=1", "-y", "repoquery",
                "--latest-limit=1", "--qf", "%{version}", name, env={**os.environ, "HOME": str(home), "LC_ALL": "C"})
    trouble = [line for line in asked.stderr.splitlines() if line.startswith("Error:")]
    return trouble[0].split(": ", 2)[-1][:95] if trouble else asked.stdout.split()[-1]


def on_the_web(steps):
    with tempfile.TemporaryDirectory() as folder:
        temp, numbers = Path(folder), itertools.count()
        (temp / "web").mkdir()
        server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Web, directory=temp / "web"))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        steps(temp, lambda name, key=None: customer(temp, url, next(numbers), name, key))
        server.shutdown()


def caught(old, new, name, *options):
    def steps(temp, ask):
        release(temp / "web", old)
        Web.meanwhile = lambda: release(temp / "web", new, *options)
        print(f"  createrepo_c {' '.join(options):20} {ask(name)}")
    on_the_web(steps)


def signed(old, new, name):
    def steps(temp, ask):
        gpg = ["gpg", "--homedir", temp / "keys", "--batch", "--quiet", "--pinentry-mode", "loopback",
               "--passphrase", ""]
        (temp / "keys").mkdir(mode=0o700)
        run(*gpg, "--quick-gen-key", "larkspur test", "rsa3072", "sign", "never", check=True)
        key, lists = temp / "key.asc", temp / "work/repodata"
        key.write_text(run(*gpg, "--armor", "--export", check=True).stdout)
        for package in (old, new):
            (temp / "work").mkdir(exist_ok=True)
            release(temp / "work", package)
            run(*gpg, "--yes", "--armor", "--detach-sign", lists / "repomd.xml", check=True)    # over the old one
            last = ["repomd.xml", "repomd.xml.asc"]
            shutil.copytree(temp / "work", temp / "web", dirs_exist_ok=True, ignore=lambda *_: last)
            for file in last:
                shutil.copy(lists / file, temp / "web/repodata")
                if package == new:
                    print(f"  {file:33} {ask(name, key)}")
            if package == old:
                print(f"  {'before':33} {ask(name, key)}")
    on_the_web(steps)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    old, new = sys.argv[1:]
    name = re.match(r"(.+?)[-_]\d", Path(old).name)[1]       # gh-2.88.0-1.x86_64.rpm and gh_2.88.0.rpm are both gh
    versions = run("createrepo_c", "--version").stdout.split()[1], run("dnf", "--version").stdout.split()[0]
    print("createrepo_c {} and dnf {}".format(*versions))
    print("published while a customer reads repomd.xml")
    caught(old, new, name)
    caught(old, new, name, "--retain-old-md=5")
    print("repomd.xml is signed, one customer after each write")
    signed(old, new, name)
