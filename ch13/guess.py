"""The other half of the toolchain: put setuptools back as well, by guessing.

    python3.11 guess.py https://github.com/pypa/packaging packaging

A wheel made by setuptools names the `wheel` package that packed it and says nothing about setuptools.
So guess: take the newest setuptools that was out when the wheel was published, and compare again.
Setuptools that old doesn't run on Python 3.12 or later. pip must be 25.3 or later, as for drill.py.
The last column says what differs in the zip around the files: clock times, or also the compression, which
depends on the library that this Python uses (import zlib; print(zlib.ZLIB_RUNTIME_VERSION)).
"""
import collections, json, pathlib, re, sys, tempfile, urllib.request, zipfile

import drill


def index(name):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=60) as reply:
        return json.load(reply)["releases"]


def newest_on(releases, moment):
    """The last ordinary release (digits and dots only) that was uploaded before the given moment."""
    out = [(files[0]["upload_time"], v) for v, files in releases.items() if files and re.fullmatch(r"[\d.]+", v)]
    return max(row for row in out if row[0] < moment)[1]


def leftover(ours, theirs):
    """What still differs in the zip around files that both wheels have?"""
    if ours is None:
        return ""
    a, b = ({e.filename: e for e in zipfile.ZipFile(path).infolist()} for path in (ours, theirs))
    fields = {"date_time": "clock times", "compress_size": "compression", "external_attr": "permissions"}
    return ", ".join(word for field, word in fields.items()
                     if any(getattr(a[n], field) != getattr(b[n], field) for n in a.keys() & b.keys()))


def main(repo, name, *wanted):
    setuptools, tally = index("setuptools"), collections.Counter()
    wheels = [(f["upload_time"], v, f["url"]) for v, files in index(name).items()
              for f in files if f["packagetype"] == "bdist_wheel" and (not wanted or v in wanted)]
    with tempfile.TemporaryDirectory() as tmp:
        mirror = pathlib.Path(tmp).resolve() / "mirror.git"
        drill.run("git", "clone", "-q", "--bare", repo, mirror).check_returncode()
        tags = drill.run("git", "-C", mirror, "tag").stdout.split()
        for i, (moment, version, url) in enumerate(sorted(wheels)):
            work = mirror.parent / str(i)
            work.mkdir()
            shipped, src = work / "shipped.whl", work / "src"
            with urllib.request.urlopen(url, timeout=60) as reply:
                shipped.write_bytes(reply.read())
            tool, number = drill.built_with(shipped)
            if tool != "bdist_wheel" or version not in tags:
                continue
            guess = newest_on(setuptools, moment)
            drill.run("git", "-c", "core.autocrlf=false", "clone", "-q", "--branch", version, "--depth", "1",
                      mirror.as_uri(), src).check_returncode()
            drill.put_back(shipped, src)
            ours = drill.build(src, work / "out", f"wheel=={number}\nsetuptools=={guess}")
            verdict = drill.compare(ours, shipped)
            tally[verdict] += 1
            print(f"{version:<9}{moment[:10]:<12}wheel=={number:<9}setuptools=={guess:<9}{verdict:<16}"
                  f"{leftover(ours, shipped)}", flush=True)
    print(", ".join(f"{n} {v}" for v, n in tally.most_common()), "- Python", sys.version.split()[0])


if __name__ == "__main__":
    main(*sys.argv[1:])
