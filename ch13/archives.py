"""What is the difference between two archives of what should be the same release?

    python archives.py first.tar.xz second.tar.xz
"""
import sys, tarfile


def sizes(path):
    """name without the top folder -> size, read without unpacking anything"""
    with tarfile.open(path) as t:
        return {m.name.split("/", 1)[1]: m.size for m in t if m.isfile()}


if __name__ == "__main__":
    a, b = map(sizes, sys.argv[1:3])
    print(len(a), "files and", len(b), "files,", len(b.keys() - a.keys()), "of them missing from the first")
    name = max(a.keys() & b.keys(), key=lambda n: abs(a[n] - b[n]))
    print("biggest change:", name, "from", a[name], "to", b[name], "bytes")
