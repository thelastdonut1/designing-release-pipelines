"""Fire drill: can we still build the versions we already shipped, and do we get the same file?

    python drill.py https://github.com/pypa/packaging packaging 14.0 21.3 26.4
    python drill.py https://github.com/pypa/packaging packaging --all

For each version, check out its tag, build it twice, and compare with the wheel that was published:

    today      with whatever build tools this machine fetches today
    recorded   with the tool version and the file times that are written inside the published wheel

A wheel is a zip file, so there are degrees of "the same": the same bytes; the same files in a different
zip; or the same program, with different packaging details in the .dist-info folder.
Needs git and pip 25.3 or later. Everything else is standard library.
Git for Windows gives text files other line endings unless autocrlf is off, and then no version would match.
"""
import calendar, collections, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, urllib.request, zipfile

os.environ["TZ"] = "UTC0"            # zip files store local time without saying where


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


def published(name):
    """version -> (date, wheel url), oldest first, from the package index"""
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=60) as reply:
        releases = json.load(reply)["releases"]
    wheels = [(f["upload_time"], version, f["url"]) for version, files in releases.items()
              for f in files if f["packagetype"] == "bdist_wheel"]
    return {version: (when[:10], url) for when, version, url in sorted(wheels)}


def built_with(wheel):
    """The tool that made the wheel, as it signed itself: ("flit", "3.9.0") or ("bdist_wheel", "0.37.0")"""
    with zipfile.ZipFile(wheel) as z:
        info = next(z.read(n).decode() for n in z.namelist() if n.endswith(".dist-info/WHEEL"))
    return re.search(r"Generator: (\S+) \(?([\d.]+)", info).groups()


def put_back(wheel, src):
    """Give the source files the times they had when the published wheel was made."""
    with zipfile.ZipFile(wheel) as z:
        for entry in z.infolist():
            when = calendar.timegm(entry.date_time + (0, 0, 0))
            for file in (src / entry.filename, src / "src" / entry.filename, src / entry.filename.split("/")[-1]):
                if file.is_file():
                    os.utime(file, (when, when))


def build(src, out, pin=None):
    cmd = [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-cache-dir", "-w", out, "."]
    if pin:
        pins = out.with_suffix(".txt")
        pins.write_text(pin + "\n")
        cmd += ["--build-constraint", pins]
    result = run(*cmd, cwd=src)
    return next(out.glob("*.whl"), None) if result.returncode == 0 else None


def compare(ours, theirs):
    if ours is None:
        return "does not build"
    if ours.read_bytes() == theirs.read_bytes():
        return "same bytes"
    a, b = ({n: z.read(n) for n in z.namelist()} for z in (zipfile.ZipFile(ours), zipfile.ZipFile(theirs)))
    if a == b:
        return "same files"
    program = lambda files: {n: data for n, data in files.items() if ".dist-info/" not in n}
    return "same program" if program(a) == program(b) else "different program"


def drill(mirror, version, url, work):
    tags = run("git", "-C", mirror, "tag").stdout.split()
    tag = next((t for t in (version, "v" + version) if t in tags), None)
    if tag is None:
        return "", "no tag", "no tag"
    shipped = work / "shipped.whl"
    with urllib.request.urlopen(url, timeout=60) as reply:
        shipped.write_bytes(reply.read())
    tool, number = built_with(shipped)
    pin = {"flit": "flit_core", "bdist_wheel": "wheel"}[tool] + "==" + number
    verdicts = []
    for kind in ("today", "recorded"):
        src, out = work / f"src-{kind}", work / kind
        run("git", "-c", "core.autocrlf=false", "clone", "-q", "--branch", tag, "--depth", "1",
            mirror.as_uri(), src).check_returncode()
        if kind == "recorded":
            put_back(shipped, src)
        verdicts.append(compare(build(src, out, pin if kind == "recorded" else None), shipped))
    return pin, *verdicts


def main(repo, name, *wanted):
    releases = published(name)
    versions = list(releases) if wanted == ("--all",) else wanted
    tally = collections.Counter()
    print(f"{'version':<9}{'published':<12}{'made with':<19}{'today':<16}recorded")
    with tempfile.TemporaryDirectory() as tmp:
        mirror = pathlib.Path(tmp).resolve() / "mirror.git"
        run("git", "clone", "-q", "--bare", repo, mirror).check_returncode()
        for i, version in enumerate(versions):
            date, url = releases[version]
            work = mirror.parent / str(i)
            work.mkdir()
            pin, today, recorded = drill(mirror, version, url, work)
            tally["today", today] += 1
            tally["recorded", recorded] += 1
            print(f"{version:<9}{date:<12}{pin:<19}{today:<16}{recorded}", flush=True)
    for kind in ("today", "recorded"):
        print(f"\n{kind}:", ", ".join(f"{n} {v}" for (k, v), n in tally.most_common() if k == kind), end="")
    print(f"\n{len(versions)} versions, Python {sys.version.split()[0]}")


if __name__ == "__main__":
    main(*sys.argv[1:])
