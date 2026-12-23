"""destinations.py counts a registry as one step and forgets to publish the draft. What if we count both?

Usage: python finer_steps.py
"""
from itertools import permutations
from destinations import DRAFT, MIRROR, POINTER, REGISTRY, Destination, stranded

FILES = [Destination(f"PyPI, file {n}", can_refuse=True, can_undo=False) for n in (1, 2)]
OPEN = Destination("publish the draft", can_refuse=True, can_undo=False)
SURE = Destination("publish the draft", can_refuse=False, can_undo=False)     # its reasons checked early


def fewest(destinations):
    """The best that any order can do. A draft has to be filled before it can be published."""
    scores = []
    for order in permutations(destinations):
        names = [d.name for d in order]
        if OPEN.name in names and names.index(OPEN.name) < names.index(DRAFT.name):
            continue
        scores.append(sum(d.can_refuse and bool(stranded(order, d)) for d in order))
    return min(scores)


if __name__ == "__main__":
    print("refusals that strand something, in the best order")
    for title, middle in (("a registry that takes one file", [REGISTRY]),
                          ("a registry that takes two files, one by one", FILES),
                          ("one file, and the draft is published", [REGISTRY, OPEN]),
                          ("the same, its reasons to refuse checked early", [REGISTRY, SURE])):
        print(f"  {title:46} {fewest([DRAFT, *middle, MIRROR, POINTER])}")
