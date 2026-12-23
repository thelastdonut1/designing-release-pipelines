"""Who gets the release first? Three ways to pick five percent, and what each does to people."""
import hashlib
import random
from collections import Counter

COPIES = [hashlib.sha256(f"copy {n}".encode()).hexdigest()[:32] for n in range(100_000)]
RELEASES = [f"2.{n}.0" for n in range(5, 25)]              # twenty releases


def place(install_id, salt):
    """Where this copy stands in the queue, from 0 to 9999. Same inputs, same place."""
    digest = hashlib.sha256(f"{salt}/{install_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % 10_000


def offered(install_id, version, percent):
    return place(install_id, salt=version) < percent * 100


def dice():
    print("1. roll dice at every check, 5 percent, one check a day")
    rng = random.Random(6)
    has_it = set()
    for day in range(1, 31):
        has_it |= {c for c in COPIES if c not in has_it and rng.random() < 0.05}
        if day in (1, 7, 14, 30):
            print(f"   day {day:2}: {len(has_it) / len(COPIES):6.1%} have it")


def even_and_stable():
    print("2. hash the install ID with the version")
    for percent in (0, 1, 5, 25, 50, 100):
        first = {c for c in COPIES if offered(c, "2.5.0", percent)}
        again = {c for c in COPIES if offered(c, "2.5.0", percent)}
        print(f"   asked for {percent:3}%, got {len(first) / len(COPIES):7.2%}, "
              f"same copies when asked again: {first == again}")
    small = {c for c in COPIES if offered(c, "2.5.0", 5)}
    large = {c for c in COPIES if offered(c, "2.5.0", 25)}
    print(f"   everyone in the 5% is also in the 25%: {small <= large}")


def fair():
    print("3. twenty releases, 5% first each time: how often was a copy among the first?")
    for name, salted in (("ID alone", False), ("ID and version", True)):
        turns = Counter()
        for version in RELEASES:
            for c in COPIES:
                turns[c] += place(c, salt=version if salted else "") < 500
        spread = Counter(turns.values())
        never = spread[0] / len(COPIES)
        one = {c for c in COPIES if place(c, "2.5.0" if salted else "") < 500}
        two = {c for c in COPIES if place(c, "2.6.0" if salted else "") < 500}
        print(f"   {name:15} never {never:5.1%}, most {max(spread):2} of 20, "
              f"in the first 5% twice running: {len(one & two) / len(one):6.1%}")


def cloned_disks():
    print("4. 300 machines set up from one disk image, install ID included")
    counts = [sum(offered("id on the image", v, 5) for _ in range(300)) for v in RELEASES]
    print(f"   in the first 5%, release by release: {counts}")


if __name__ == "__main__":
    dice()
    even_and_stable()
    fair()
    cloned_disks()
