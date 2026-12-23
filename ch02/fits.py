"""Where does a version string fit? Real tools where there is one, Microsoft's published limits for the rest.

    python fits.py                 run it where which_is_newest.py works (npm semver, packaging, dpkg)

Windows limits: a program's version is four 16-bit numbers (VERSIONINFO resource), an installer's is three that
count, up to 255, 255 and 65,535 (ProductVersion property). Letters have no place in either.
"""
import re, subprocess

VERSIONS = ["2026.12.1", "2026.04.1", "26.12.1", "2.10.0-rc.1", "2.8.0.8"]


def npm(version: str) -> str:
    code = "console.log(require('semver').valid(process.argv[1]))"
    said = subprocess.run(["node", "-e", code, version], capture_output=True, text=True, check=True).stdout.strip()
    return "no" if said == "null" else said


def pip(version: str) -> str:
    from packaging.version import InvalidVersion, Version
    try:
        return str(Version(version))
    except InvalidVersion:
        return "no"


def dpkg(version: str) -> str:
    return "no" if subprocess.run(["dpkg", "--validate-version", version], capture_output=True).returncode else version


def windows(version: str, limits: tuple[int, ...]) -> str:
    if not re.fullmatch(r"\d+(\.\d+)*", version):
        return "no"
    parts = [int(part) for part in version.split(".")]
    if any(part > limit for part, limit in zip(parts, limits)):
        return "no"
    return ".".join(map(str, parts[:len(limits)]))


print(f"{'':14}{'npm':14}{'pip':14}{'dpkg':14}{'program':12}installer")
for v in VERSIONS:
    print(f"{v:14}{npm(v):14}{pip(v):14}{dpkg(v):14}{windows(v, (65535,) * 4):12}{windows(v, (255, 255, 65535))}")
