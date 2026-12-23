"""Build two versions of a tiny .deb and watch dpkg install, upgrade, fail, resume, remove and purge them.

Needs dpkg (any Debian or Ubuntu). Everything happens in a private folder: dpkg gets its own root and its own
database, and the maintainer scripts below only append to a log in that folder. Run it as an ordinary user.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

WORK = Path(tempfile.mkdtemp(prefix="deb-walk-"))
ROOT, LOG = WORK / "root", WORK / "calls.log"
SCRIPT = """#!/bin/sh
printf '%s %-9s %-26s program on disk: %s\\n' '{version}' '{name}' "$*" \\
  "$(cat "$DPKG_ROOT/usr/bin/larkspur" 2>/dev/null || echo none)" >> '{log}'
{extra}
exit 0
"""


def build(version: str, setting: str, extra=None) -> Path:
    tree = WORK / f"src-{version}"
    shutil.rmtree(tree, ignore_errors=True)
    for path, text in {"usr/bin/larkspur": version + "\n", "etc/larkspur.conf": setting,
                       "DEBIAN/conffiles": "/etc/larkspur.conf\n",
                       "DEBIAN/control": f"Package: larkspur\nVersion: {version}\nArchitecture: all\n"
                                         "Maintainer: Larkspur <nobody@example.com>\nDescription: made up\n"}.items():
        (tree / path).parent.mkdir(parents=True, exist_ok=True)
        (tree / path).write_text(text)
    for name in ("preinst", "postinst", "prerm", "postrm"):
        script = tree / "DEBIAN" / name
        script.write_text(SCRIPT.format(version=version, name=name, log=LOG, extra=(extra or {}).get(name, "")))
        script.chmod(0o755)
    for folder in [tree, *(p for p in tree.rglob("*") if p.is_dir())]:
        folder.chmod(0o755)
    out = WORK / f"larkspur_{version}_all.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", tree, out], check=True, capture_output=True)
    return out


def dpkg(*args) -> int:
    base = ["dpkg", f"--root={ROOT}", f"--log={WORK / 'dpkg.log'}", "--force-not-root,script-chrootless,bad-path"]
    done = subprocess.run([*base, *map(str, args)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode and "-v" in sys.argv:
        print(done.stderr)
    return done.returncode


def show(title: str, code: int):
    status = subprocess.run(["dpkg-query", f"--admindir={ROOT / 'var/lib/dpkg'}", "-W", "-f=${Version} ${Status}",
                             "larkspur"], capture_output=True, text=True).stdout or "not in the database"
    print(f"\n{title}   (dpkg exit code {code})")
    print("".join("  " + line for line in LOG.read_text().splitlines(True)) if LOG.exists() else "", end="")
    conf = ROOT / "etc/larkspur.conf"
    extras = [p.name for p in (ROOT / "etc").glob("larkspur.conf.*")] if (ROOT / "etc").exists() else []
    print(f"  = {status}; settings: {conf.read_text().strip() if conf.exists() else 'none'}"
          + (f"; also {', '.join(extras)}" if extras else ""))
    LOG.unlink(missing_ok=True)


if __name__ == "__main__":
    assert os.name == "posix" and os.geteuid() != 0, "run this as an ordinary user, not as root"
    (ROOT / "var/lib/dpkg/info").mkdir(parents=True)
    (ROOT / "var/lib/dpkg/updates").mkdir()
    (ROOT / "var/lib/dpkg/status").touch()
    old, new = build("2.4.0", "theme=light\n"), build("2.4.1", "theme=auto\n")
    show("install 2.4.0", dpkg("-i", old))
    show("upgrade to 2.4.1", dpkg("-i", new))

    fails = "[ -e '%s/license' ] || { echo 'no licence file' >&2; exit 1; }" % WORK
    broken = build("2.4.2", "theme=auto\n", {"postinst": fails})
    show("upgrade to 2.4.2, whose postinst fails", dpkg("-i", broken))
    (WORK / "license").touch()
    show("the cause is fixed, dpkg --configure larkspur", dpkg("--configure", "larkspur"))

    stops = build("2.4.3", "theme=auto\n", {"preinst": "exit 1"})
    show("upgrade to 2.4.3, whose preinst fails", dpkg("-i", stops))

    (ROOT / "etc/larkspur.conf").write_text("theme=dark\n")
    show("the administrator edits the settings, then upgrades to 2.4.4 with nobody there to answer",
         dpkg("-i", build("2.4.4", "theme=solar\n")))
    show("again, told to keep the old file: dpkg --force-confold --configure larkspur",
         dpkg("--force-confold", "--configure", "larkspur"))
    show("the installed version's prerm turns out to be broken, upgrade to 2.4.6",
         dpkg("--force-confold", "-i", build("2.4.5", "theme=solar\n", {"prerm": '[ "$1" != upgrade ] || exit 1'}))
         or LOG.unlink() or dpkg("--force-confold", "-i", build("2.4.6", "theme=solar\n")))

    killer = build("2.4.7", "theme=solar\n", {"postrm": "true"})
    dying = '[ "$1" != upgrade ] || [ ! -e "%s/kill" ] || kill -9 $PPID' % WORK
    dpkg("--force-confold", "-i", build("2.4.6", "theme=solar\n", {"postrm": dying}))
    LOG.unlink()
    (WORK / "kill").touch()
    show("upgrade to 2.4.7, with dpkg itself killed on the way", dpkg("--force-confold", "-i", killer))
    (WORK / "kill").unlink()
    show("the same command again", dpkg("--force-confold", "-i", killer))
    show("remove", dpkg("-r", "larkspur"))
    show("purge", dpkg("-P", "larkspur"))
    shutil.rmtree(WORK)
