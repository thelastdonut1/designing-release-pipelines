"""You had to rebuild to change the name. Make a script prove that nothing else changed.

usage: python3 only_the_name.py typescript 5.9.1-rc 5.9.2
Downloads both packages from registry.npmjs.org and compares every line of every file.
"""
import difflib
import io
import json
import sys
import tarfile
import urllib.request

REGISTRY = "https://registry.npmjs.org"


def files(name, version):
    url = json.load(urllib.request.urlopen(f"{REGISTRY}/{name}/{version}"))["dist"]["tarball"]
    data = urllib.request.urlopen(url).read()
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def main(name, candidate, final):
    old, new = files(name, candidate), files(name, final)
    differ = [f for f in sorted(set(old) | set(new)) if old.get(f) != new.get(f)]
    print(f"{name} {candidate} -> {final}: {len(new)} files, {len(differ)} differ")
    surprises = 0
    for f in differ:
        a, b = (x.get(f, b"").decode("utf-8", "replace").splitlines() for x in (old, new))
        for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() \
                if len(a) < 5_000 else [("replace", n, n + 1, n, n + 1)
                                        for n in range(max(len(a), len(b)))
                                        if a[n:n + 1] != b[n:n + 1]]:
            if op == "equal":
                continue
            before, after = "\n".join(a[i:j]), "\n".join(b[k:m])
            only_name = before.replace(candidate, final) == after
            surprises += not only_name
            print(f"  {f}:{k + 1}  {'the name' if only_name else 'SOMETHING ELSE'}")
            if not only_name:
                print(f"    - {before.strip()[:70]}\n    + {after.strip()[:70]}")
    print(f"changes that are not the name: {surprises}")


if __name__ == "__main__":
    main(*sys.argv[1:])
