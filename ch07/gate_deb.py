"""Put five .deb packages through the installer gate. All of them claim to be Larkspur 2.4.1, and one is fit to publish.

    python gate_deb.py              needs dpkg (any Debian or Ubuntu). The "machine" is a private folder with a package
                                    database of its own, so run this as an ordinary user
    python gate_deb.py --really     installs the first one on this machine itself. Needs root, in a container or on a
                                    machine that you can lose
"""
import hashlib, os, shutil, subprocess, sys, tempfile
from pathlib import Path

from gate import gate

HOME = "usr/lib/larkspur/"
PROGRAM = {HOME + "larkspur.py": "from engine import draw\nprint('larkspur 2.4.1:', draw('hello'))\n",
           HOME + "engine.py": "def draw(text):\n    return text.upper()\n"}
THEMED = {**PROGRAM, HOME + "engine.py": "import theme\n\ndef draw(text):\n    return theme.DARK + text.upper()\n"}
OLD = {**PROGRAM, HOME + "larkspur.py": PROGRAM[HOME + "larkspur.py"].replace("2.4.1", "2.4.0")}
CRON = "#!/bin/sh\nmkdir -p $DPKG_ROOT/etc/cron.d\necho '* * * * * nobody larkspur --sync' > $DPKG_ROOT/etc/cron.d/larkspur\n"
PACKAGES = {  # name: (what the build says it made, what ended up in the package, script to run after unpacking)
    "the release": (PROGRAM, PROGRAM, None),
    "packed from a working folder": (PROGRAM, {**PROGRAM, HOME + ".env": "UPLOAD_TOKEN=not-a-real-one\n",
                                               HOME + "larkspur.debug": "symbols\n"}, None),
    "a library that only we have": (THEMED, THEMED, None),
    "yesterday's files": (PROGRAM, OLD, None),
    "a script that nobody undid": (PROGRAM, PROGRAM, CRON),
}


def build(work: Path, files: dict, script) -> Path:
    tree = work / "tree"
    control = ("Package: larkspur\nVersion: 2.4.1\nArchitecture: all\n"
               "Maintainer: Larkspur <nobody@example.com>\nDescription: made up\n")
    for path, text in {**files, "DEBIAN/control": control, **({"DEBIAN/postinst": script} if script else {})}.items():
        (tree / path).parent.mkdir(parents=True, exist_ok=True)
        (tree / path).write_text(text)
    for item in [tree, *tree.rglob("*")]:
        item.chmod(0o755)
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", tree, work / "larkspur.deb"], check=True,
                   capture_output=True)
    return work / "larkspur.deb"


def try_package(made: dict, packed: dict, script) -> list:
    work = Path(tempfile.mkdtemp(prefix="gate-"))
    machine = work / "machine"
    (machine / "var/lib/dpkg/info").mkdir(parents=True)
    (machine / "var/lib/dpkg/updates").mkdir()
    (machine / "var/lib/dpkg/status").touch()
    (machine / "etc").mkdir()
    (machine / "etc/hosts").write_text("127.0.0.1 localhost\n")
    dpkg = ["dpkg", f"--root={machine}", f"--log={work / 'log'}", "--force-not-root,script-chrootless,bad-path"]
    try:
        return gate({p: hashlib.sha256(t.encode()).hexdigest() for p, t in made.items()}, "2.4.1",
                    install=[[*dpkg, "-i", build(work, packed, script)]],
                    start=[sys.executable, "-B", machine / HOME / "larkspur.py"],
                    remove=[*dpkg, "-P", "larkspur"], machine=machine)
    finally:
        shutil.rmtree(work)


def on_the_build_machine(files: dict) -> str:
    """Start the same program where the missing library happens to be installed."""
    with tempfile.TemporaryDirectory() as tmp:
        for path, text in {**files, "site/theme.py": 'DARK = "* "\n'}.items():
            (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
            (Path(tmp) / path).write_text(text)
        return subprocess.run([sys.executable, "-B", f"{tmp}/{HOME}larkspur.py"], capture_output=True, text=True,
                              env={**os.environ, "PYTHONPATH": f"{tmp}/site"}).stdout.strip()


def really():
    """The machine is the one that this program runs on."""
    with tempfile.TemporaryDirectory() as tmp:
        package = build(Path(tmp), PROGRAM, None)
        print("the release, really installed:", gate({p: hashlib.sha256(t.encode()).hexdigest() for p, t in PROGRAM.items()}, "2.4.1",
              install=[["dpkg", "-i", package]], start=[sys.executable, "-B", f"/{HOME}larkspur.py"], remove=["dpkg", "-P", "larkspur"])
              or "nothing to report")


if __name__ == "__main__":
    if "--really" in sys.argv:
        sys.exit(really())
    assert os.name == "posix" and os.geteuid() != 0, "run this as an ordinary user, not as root"
    for name, (made, packed, script) in PACKAGES.items():
        problems = try_package(made, packed, script) or ["nothing to report"]
        print(f"{name:30}" + f"\n{'':30}".join(problems))
    print("\nthe third one, started on the build machine:", on_the_build_machine(THEMED))
