"""Walk a tiny .rpm through an installation, two upgrades and a removal. Its scripts write down who runs, and what RPM told them.

    python rpm_walk.py          needs rpm and rpmbuild (Fedora: rpm-build; Debian and Ubuntu: rpm)

Everything happens in a private folder with a package database of its own. rpm accepts our unsigned packages, and leaves out
plugins: with them, Ubuntu's RPM 6 gives each script a /tmp of its own, without our folder in it. The number behind each script is how many
versions of the package will be left when RPM is done with that package. Two scripts fail on purpose: the last one of 2.4.2,
when its files are in place, and the first one of 2.4.3, before there are any.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

SCRIPTS = ("pre", "post", "preun", "postun")
SPEC = """Name: larkspur
Version: {version}
Release: 1
Summary: made up
License: none
BuildArch: noarch
%description
made up
%install
mkdir -p %{{buildroot}}{home}
echo {version} > %{{buildroot}}{home}/version
%files
{home}
"""


def build(work: Path, version: str, fails: str = "") -> Path:
    spec = SPEC.format(version=version, home=work / "machine/larkspur")
    for script in SCRIPTS:
        spec += (f'%{script}\necho "{version} %{script} $1 $(cat {work}/machine/larkspur/version 2>/dev/null || echo none)" >> {work}/diary\n'
                 + ("exit 1\n" if script == fails else ""))
    (work / "larkspur.spec").write_text(spec)
    subprocess.run(["rpmbuild", "-bb", "--quiet", "--define", f"_topdir {work}/build", work / "larkspur.spec"], check=True, capture_output=True)
    return next((work / "build").rglob(f"larkspur-{version}-1.noarch.rpm"))


def rpm(work: Path, title: str, *command):
    (work / "diary").unlink(missing_ok=True)
    done = subprocess.run(["rpm", "--dbpath", work / "database", "--nodeps", "--nosignature", "--noplugins", *command], capture_output=True, text=True)
    print(f"\n{title}   (rpm exit code {done.returncode})")
    if not (work / "diary").exists():
        sys.exit("  no script has run. rpm said: " + done.stderr.replace(str(work), "").strip())
    for line in (work / "diary").read_text().splitlines():
        version, script, count, disk = line.split()
        print(f"  {version} {script:9} {count}   program on disk: {disk}")
    print("".join(f"  {line.replace(str(work), '')}\n" for line in done.stderr.splitlines() if "failed" in line), end="")
    known = subprocess.run(["rpm", "--dbpath", work / "database", "-q", "larkspur"], capture_output=True, text=True).stdout.split()
    print("  = in the database:", " ".join(known) if "not" not in known else "nothing")


if __name__ == "__main__":
    if not (shutil.which("rpm") and shutil.which("rpmbuild")):
        sys.exit("needs rpm and rpmbuild")
    os.environ["LC_ALL"] = "C"
    with tempfile.TemporaryDirectory(prefix="rpm-") as folder:
        work = Path(folder).resolve()
        (work / "machine").mkdir()
        rpm(work, "install 2.4.0", "-i", build(work, "2.4.0"))
        rpm(work, "upgrade to 2.4.1", "-U", build(work, "2.4.1"))
        rpm(work, "upgrade to 2.4.2, whose %post fails", "-U", build(work, "2.4.2", fails="post"))
        rpm(work, "upgrade to 2.4.3, whose %pre fails", "-U", build(work, "2.4.3", fails="pre"))
        rpm(work, "remove", "-e", "larkspur")
