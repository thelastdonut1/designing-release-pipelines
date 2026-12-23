"""One release, several destinations, no shared switch. In which order?

Each destination gets two yes or no questions:
  can_refuse   could it turn these exact bytes down for good? (name taken, file too big, bad metadata)
  can_undo     if it accepted and we change our minds, can we take it back without a trace?
"""
from dataclasses import dataclass
from itertools import permutations


@dataclass(frozen=True)
class Destination:
    name: str
    can_refuse: bool
    can_undo: bool


DRAFT = Destination("draft release", can_refuse=True, can_undo=True)
REGISTRY = Destination("package registry", can_refuse=True, can_undo=False)
SECOND = Destination("second registry", can_refuse=True, can_undo=False)
MIRROR = Destination("mirror bucket", can_refuse=False, can_undo=True)
POINTER = Destination("latest pointer", can_refuse=False, can_undo=False)


def stranded(order, refuses):
    """One destination says no. Undo what can be undone. What is still out there, in public?"""
    before = order[:order.index(refuses)]
    return [d.name for d in before if not d.can_undo]


def survey(destinations):
    """For every order, count the refusals that leave something behind."""
    scores = {}
    for order in permutations(destinations):
        bad = [d for d in order if d.can_refuse and stranded(order, d)]
        scores.setdefault(len(bad), []).append(order)
    return scores


def verdict(bad, chances):
    if bad == 0:
        return "nothing is left behind, whoever says no"
    if bad == chances:
        return "something is left behind, whoever says no"
    return f"something is left behind after {bad} of the {chances} possible refusals"


if __name__ == "__main__":
    for destinations in ([DRAFT, REGISTRY, MIRROR, POINTER],
                         [DRAFT, REGISTRY, SECOND, MIRROR, POINTER]):
        scores = survey(destinations)
        chances = sum(d.can_refuse for d in destinations)
        print(f"{len(destinations)} places, {sum(map(len, scores.values()))} orders, "
              f"{chances} places that can say no")
        for bad in sorted(scores):
            print(f"  {len(scores[bad]):3} orders: {verdict(bad, chances)}")
        print("the best ones, or the first four of them:")
        for order in scores[min(scores)][:4]:
            print("     ", " > ".join(d.name for d in order))
