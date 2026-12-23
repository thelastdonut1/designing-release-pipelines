"""You had to rebuild to change the name. Make a script prove that nothing else changed.

Usage: python only_the_name.py typescript 5.9.1-rc 5.9.2
Downloads both packages from registry.npmjs.org and compares every line of every file. Exits with 1 if anything
but the name has changed, so that a pipeline stops there. For packages from somewhere else, replace `files`.
"""
import difflib, io, json, sys, tarfile, urllib.request

REGISTRY = "https://registry.npmjs.org"


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as reply:
        return reply.read()


def files(name, version):
    """What is in the package, as a dictionary from file name to bytes."""
    package = fetch(json.loads(fetch(f"{REGISTRY}/{name}/{version}"))["dist"]["tarball"])
    with tarfile.open(fileobj=io.BytesIO(package)) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def changes(a, b):
    """The places where two lists of lines differ. In a long file, line by line, because that is much faster."""
    if len(a) < 5_000:
        return [op[1:] for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op[0] != "equal"]
    return [(n, n + 1, n, n + 1) for n in range(max(len(a), len(b))) if a[n:n + 1] != b[n:n + 1]]


def compare(old, new, candidate, final):
    """Print each difference, and count the ones that are not the name."""
    surprises = 0
    for f in sorted({*old, *new}):
        if f not in old or f not in new:
            surprises += 1
            print(f"  {f}  SOMETHING ELSE: the whole file is {'gone' if f in old else 'new'}")
            continue
        a, b = old[f].splitlines(keepends=True), new[f].splitlines(keepends=True)   # bytes, so nothing gets lost
        for i, j, k, m in changes(a, b):
            before, after = b"".join(a[i:j]), b"".join(b[k:m])
            only_name = before.replace(candidate.encode(), final.encode()) == after
            surprises += not only_name
            print(f"  {f}:{k + 1}  {'the name' if only_name else 'SOMETHING ELSE'}")
            if not only_name:
                for sign, text in (("-", before), ("+", after)):
                    print(f"    {sign} {text.decode('utf-8', 'replace').strip()[:70]}")
    return surprises


def main(name, candidate, final):
    old, new = files(name, candidate), files(name, final)
    differ = sum(old.get(f) != new.get(f) for f in {*old, *new})
    print(f"{name} {candidate} -> {final}: {len(new)} files, {differ} differ")
    surprises = compare(old, new, candidate, final)
    print(f"changes that are not the name: {surprises}")
    return surprises > 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]) if len(sys.argv) == 4 else __doc__)
