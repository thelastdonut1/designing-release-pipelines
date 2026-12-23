"""Hit every write of a release with every kind of trouble, once each, and look at what is left.

A release of six files needs eight writes: create the draft, upload six times, publish.
Usage: python fault_matrix.py [-v]
"""
import sys, time
from pathlib import Path
from clients import FILES, dist
from publish import Refused, Repo, Unknown, publish
from stand_in import GitHub, serve

WRITES = 8
LOST = ("request lost", "reply lost")
ALL = LOST + ("bad gateway", "hangs", "late")


def ours(github, folder):
    server = serve(github)
    github.base = f"http://127.0.0.1:{server.server_port}"
    github.tags["v2.4.1"] = "a" * 40        # the tag that started the run
    files = {p.name: p for p in sorted(Path(folder).glob("larkspur-*"))}
    try:
        publish(Repo(github.base, "larkspur/larkspur", "dummy", patience=0.5), "v2.4.1", files,
                run=4711, wait=0.2)
        result = 0, ""
    except (Unknown, Refused) as error:
        result = 1, str(error)
    server.shutdown()
    return result


def matrix(tool, kinds=LOST, verbose=False, **options):
    rows = []
    for nth in range(1, WRITES + 1):
        for kind in kinds:
            github = GitHub(trouble=lambda n, request: kind if n == nth else None)
            with dist() as folder:
                first = tool(github, folder, **options)
                if kind == "late":
                    time.sleep(2.5)             # let the late request land before we count
                whole = [r for r in github.public() if len(r["assets"]) == len(FILES)]
                row = {"nth": nth, "kind": kind, "said": "ok" if first[0] == 0 else "failed",
                       "public": bool(whole), "was public": bool(github.published_with),
                       "drafts": sum(r["draft"] for r in github.releases.values())}
                if first[0]:
                    github.trouble = lambda n, request: None
                    second = tool(github, folder, **options)
                    row["again"] = "ok" if second[0] == 0 else "failed"
                whole = [r for r in github.public() if len(r["assets"]) == len(FILES)]
                row["end"] = bool(whole)
                row["end drafts"] = sum(r["draft"] for r in github.releases.values())
                rows.append(row)
                if verbose:
                    print("   ", row)
    return rows


def summary(name, rows):
    n = len(rows)
    print(f"{name}\n"
          f"    released on the first run        {sum(r['said'] == 'ok' and r['public'] for r in rows):2} of {n}\n"
          f"    released after one more run      {sum(r['end'] for r in rows):2} of {n}\n"
          f"    was public, then deleted         "
          f"{sum(r['was public'] and not r['public'] for r in rows):2} of {n}\n"
          f"    stray drafts left at the end     {sum(r['end drafts'] for r in rows):2}")


if __name__ == "__main__":
    verbose = "-v" in sys.argv
    summary("look, then act", matrix(ours, verbose=verbose))
    summary("look, then act, with all five kinds of trouble", matrix(ours, ALL, verbose))
