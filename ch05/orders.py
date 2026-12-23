"""Three ways to publish the same six files, stopped at every possible point.

A shelf is a dictionary: name -> content. Writing one name is atomic, writing several is not,
which is what an object store promises.
"""
from collections import Counter

FILES = ["win-x64.zip", "setup.exe", "linux-x64.tar.gz", "sbom.json", "notes.md", "SHA256SUMS"]


def write(name, content):
    return lambda shelf: shelf.__setitem__(name, content)


def in_place(version):
    return [write(name, f"{version} {name}") for name in FILES]


def pointer_first(version):
    return [write("latest", version)] + versioned(version)


def pointer_last(version):
    return versioned(version) + [write("latest", version)]


def versioned(version):
    return [write(f"{version}/{name}", f"{version} {name}") for name in FILES]


def customer(shelf):
    """Download everything the way a customer would, and say what arrived."""
    folder = f"{shelf['latest']}/" if "latest" in shelf else ""
    got = [shelf.get(folder + name) for name in FILES]
    versions = {content.split()[0] for content in got if content}
    if None in got:
        return "broken"                     # a file is missing
    return versions.pop() if len(versions) == 1 else "broken"        # or two releases are mixed


def fresh(order):
    shelf = {}
    for step in order("2.4.0"):
        step(shelf)
    return shelf


def no_failure(order):
    """A customer looks before the release, after each step, and at the end."""
    shelf = fresh(order)
    seen = [customer(shelf)]
    for step in order("2.4.1"):
        step(shelf)
        seen.append(customer(shelf))
    return seen


def one_failure(order):
    """Stop at every step, once with the write lost and once with only the reply lost."""
    seen = []
    for stop in range(len(order("2.4.1"))):
        for write_lands in (False, True):
            shelf = fresh(order)
            for n, step in enumerate(order("2.4.1")):
                if n < stop or write_lands:
                    step(shelf)
                if n == stop:
                    break
            seen.append(customer(shelf))
    return seen


def tally(seen):
    count = Counter(seen)
    return "  ".join(f"{count[what]:2} {what}" for what in ("2.4.0", "2.4.1", "broken"))


if __name__ == "__main__":
    for title, run in (("customers who arrive during a release that never fails", no_failure),
                       ("what customers are left with after one failure", one_failure)):
        print(title)
        for order in (in_place, pointer_first, pointer_last):
            print(f"  {order.__name__:14} {tally(run(order))}")
