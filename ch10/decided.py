"""Does every finding of the scan have a decision? The release waits until it does.

    python decided.py scan.json decisions.json              or, without arguments, on made-up findings

A decision names the flaw, the part with its version, what was decided, by whom, on which day, why, and until when it holds.
"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path


def undecided(findings: list, decisions: list, today: str) -> list:
    """Findings without a decision that lets the release go, for exactly this part and version, and still valid today."""
    holds = {(d["flaw"], d["part"]) for d in decisions
             if d["decision"] in ("not affected", "accepted") and d["why"] and d["look again"] > today}
    return [f"{f['flaw']} in {f['part']}" for f in findings if (f["flaw"], f["part"]) not in holds]


if __name__ == "__main__":
    today = datetime.now(timezone.utc).date().isoformat()
    if len(sys.argv) > 2:
        found, decided = (json.loads(Path(a).read_text(encoding="utf-8")) for a in sys.argv[1:3])
        waiting = undecided(found["findings"], decided, today)
        print("\n".join("no decision: " + w for w in waiting) or "every finding has a decision")
        sys.exit(bool(waiting))
    finding = [{"flaw": "EXAMPLE-2026-1", "part": "pkg:pypi/a-made-up-part@2.0"}]
    good = {**finding[0], "decision": "not affected", "by": "whoever knows the code", "on": "2026-12-23",
            "why": "we never call the function at fault", "look again": "9999-12-31"}
    for label, decisions in (("no decision at all", []), ("one that fits", [good]), ("one for version 1.9", [{**good, "part": "pkg:pypi/a-made-up-part@1.9"}]),
                             ("one that has run out", [{**good, "look again": "2026-12-01"}]), ("one without a reason", [{**good, "why": ""}]),
                             ("decided: fix first", [{**good, "decision": "fix first"}])):
        print(f"{label:22}{'; '.join(undecided(finding, decisions, today)) or 'released'}")
