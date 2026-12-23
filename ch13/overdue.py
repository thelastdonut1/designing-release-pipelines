"""Will everything still be alive on release day, and has anything already gone quiet?

    python overdue.py dates.json TODAY NEXT_RELEASE        (dates as 2026-12-22)

Two kinds of entry: something that ends on a date, and something that should have succeeded by now.
Exits with 1 if anything needs attention, so a pipeline can run it as its first step.
"""
import datetime, json, sys


def overdue(entries, today, release):
    date = datetime.date.fromisoformat
    for name, e in entries.items():
        if "ends" in e:
            if date(e["ends"]) <= release:
                yield name, f"ends {(release - date(e['ends'])).days} days before the next release"
        else:
            quiet = (today - date(e["last_success"])).days
            if quiet > e["every_days"]:
                yield name, f"last worked {quiet} days ago, limit {e['every_days']}"


if __name__ == "__main__":
    today, release = map(datetime.date.fromisoformat, sys.argv[2:4])
    found = list(overdue(json.load(open(sys.argv[1])), today, release))
    for name, why in found:
        print(f"{name:<26} {why}")
    sys.exit(bool(found))
