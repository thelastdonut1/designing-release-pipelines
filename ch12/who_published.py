"""Ask the Python package index who published each release of a project.

    python who_published.py urllib3 6

PyPI keeps a signed record for files that arrived with one. The record names the repository, workflow file and
environment that did the publishing. A release that breaks the pattern is worth a phone call.
"""
import json, sys, urllib.request


def get(url: str, kind: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": f"application/vnd.pypi.{kind}.v1+json"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)


def publisher(file: dict) -> str:
    if not file.get("provenance"):
        return "NO RECORD"
    who = get(file["provenance"], "integrity")["attestation_bundles"][0]["publisher"]
    return f"{who['repository']}  {who['workflow']}  environment {who['environment'] or '(none)'}"


def releases(project: str) -> list[tuple[str, str, str]]:
    page = get(f"https://pypi.org/simple/{project}/", "simple")
    out = []
    for version in page["versions"]:
        files = [f for f in page["files"] if f"-{version}-" in f["filename"] or f"-{version}.tar.gz" in f["filename"]]
        if files:
            out.append((min(f["upload-time"] for f in files)[:10], version, files))
    return sorted(out, key=lambda row: row[0])


if __name__ == "__main__":
    project, count = sys.argv[1], int(sys.argv[2])
    for day, version, files in releases(project)[-count:]:
        print(day, version.ljust(7), " | ".join(sorted({publisher(f) for f in files})))
