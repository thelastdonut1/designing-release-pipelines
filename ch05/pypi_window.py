"""How long was a release on PyPI half there? PyPI records when each file arrived.

Usage: python pypi_window.py name==version [name==version ...]
"""
import json, statistics, sys, urllib.request
from datetime import datetime


def arrivals(spec):
    name, version = spec.split("==")
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=60) as reply:
        files = json.load(reply)["urls"]
    return sorted((datetime.fromisoformat(f["upload_time_iso_8601"]), f["packagetype"]) for f in files)


if __name__ == "__main__":
    rows = []
    for spec in sys.argv[1:] or sys.exit(__doc__):
        files = arrivals(spec)
        seconds = round((files[-1][0] - files[0][0]).total_seconds())
        place = [n for n, (_, kind) in enumerate(files, 1) if kind == "sdist"]
        rows.append((seconds, spec, len(files), place[0] if place else None))
    for seconds, spec, count, place in sorted(rows):
        print(f"{spec:24}{count:3} files over {seconds:6} s   source archive was file {place}")
    print(f"median {statistics.median(r[0] for r in rows):.0f} s; source archive last in "
          f"{sum(r[2] == r[3] for r in rows)} of {len(rows)}")
