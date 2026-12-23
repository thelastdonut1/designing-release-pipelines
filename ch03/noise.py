"""Can you see a real change among accidental ones?

Ben's copy of the compression library is slightly different: MAX_RUN is 256 where Ana has 258.
We compare the two programs with the four leaks open, and again with them closed.
"""
import argparse, json, tempfile
from pathlib import Path
from two_builds import ALL, differing, pair


def other_library(root: Path) -> None:
    f = root / "src" / "squeeze.c"
    text = f.read_text()
    assert "#define MAX_RUN 258" in text
    f.write_text(text.replace("#define MAX_RUN 258", "#define MAX_RUN 256"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", default="gcc")
    ap.add_argument("--json")
    o = ap.parse_args()
    rows = []
    print(f"{'':<20}{'same library':>14}{'different library':>20}")
    with tempfile.TemporaryDirectory() as t:
        for label, fixes in (("leaks open", ()), ("leaks closed", ALL)):
            counts = []
            for change in (None, other_library):
                a, b = pair(Path(t), fixes, o.cc, change)
                d = differing(a, b)
                counts.append(len(d))
                rows.append({"leaks": label, "library": "other" if change else "same", "size": len(a), "differ": d})
            print(f"{label:<20}{counts[0]:>8} bytes{counts[1]:>14} bytes")
    if o.json:
        Path(o.json).write_text(json.dumps(rows))
