"""Try a finished package on a machine that has never seen it, and list every reason not to publish it.

gate() works with any package format: it is given the commands that install, start and remove the program. Below it
are five packages of Larkspur to try it on. They need dpkg (any Debian or Ubuntu). The "machine" is a private folder
with its own package database, so run this as an ordinary user.
"""
import hashlib, os, shutil, subprocess, sys, tempfile
from pathlib import Path

SUCCESS = (0, 3010, 1641)                                   # the last two are Windows Installer's "restart needed"


def contents(machine: Path) -> dict:
    """Every file on the machine with its hash, except the package manager's own records."""
    files = (p for p in machine.rglob("*") if p.is_file() and "var/lib/dpkg" not in p.as_posix())
    return {p.relative_to(machine).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def run(command: list) -> tuple:
    """No keyboard, no developer settings, and no waiting for ever."""
    clean = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
    done = subprocess.run(command, env=clean, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
    return done.returncode, (done.stdout + done.stderr).strip().split("\n")[-1]


# Every reason not to publish this file. `expected` maps each path to the hash that the build recorded.
def gate(machine, expected, version, install, start, remove) -> list:
    problems, before = [], contents(machine)
    code, _ = run(install)
    if code not in SUCCESS:
        problems.append(f"the installer returned {code}")
    added = {p: sha for p, sha in contents(machine).items() if before.get(p) != sha}
    for path in sorted(set(expected) | set(added)):
        if path not in added:
            problems.append(f"missing: {path}")
        elif path not in expected:
            problems.append(f"not on the list: {path}")
        elif added[path] != expected[path]:
            problems.append(f"not the file we built: {path}")
    code, said = run(start)
    if code or version not in said:
        problems.append(f"start: {said}")
    code, _ = run(remove)
    after = contents(machine)
    problems += [f"left behind: {p}" for p in after if p not in before]
    problems += [f"not ours, and changed: {p}" for p in before if after.get(p) != before[p]]
    return problems + ([f"removing it returned {code}"] if code not in SUCCESS else [])


# ---- five packages of a made-up program -----------------------------------------------------------------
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
        return gate(machine, {p: hashlib.sha256(t.encode()).hexdigest() for p, t in made.items()}, "2.4.1",
                    install=[*dpkg, "-i", build(work, packed, script)],
                    start=[sys.executable, "-B", machine / HOME / "larkspur.py"],
                    remove=[*dpkg, "-P", "larkspur"])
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


if __name__ == "__main__":
    assert os.name == "posix" and os.geteuid() != 0, "run this as an ordinary user, not as root"
    for name, (made, packed, script) in PACKAGES.items():
        problems = try_package(made, packed, script) or ["nothing to report"]
        print(f"{name:30}" + f"\n{'':30}".join(problems))
    print("\nthe third one, started on the build machine:", on_the_build_machine(THEMED))
