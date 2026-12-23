"""How many release lines has Node.js had to patch at once? Counted from its own schedule.json.

usage: python3 support_lines.py path/to/nodejs__Release/schedule.json
"""
import datetime
import json
import sys


def main(path):
    lines = [(name, datetime.date.fromisoformat(v["start"]), datetime.date.fromisoformat(v["end"]))
             for name, v in json.load(open(path)).items()]

    def alive(day):
        return [name for name, start, end in lines if start <= day <= end]

    start, end = datetime.date(2018, 1, 1), datetime.date(2026, 1, 1)
    counts = [len(alive(start + datetime.timedelta(n))) for n in range((end - start).days)]
    print(f"2018 to 2025: {min(counts)} to {max(counts)} lines supported at once, "
          f"average {sum(counts) / len(counts):.1f}")
    for day in ("2020-05-01", "2023-04-20", "2025-11-01"):
        print(f"  {day}  {' '.join(alive(datetime.date.fromisoformat(day)))}")


if __name__ == "__main__":
    main(sys.argv[1])
