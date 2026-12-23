"""10,000 installed copies, each asking for updates once a day at its own time.

2.5.0 has a fault: on 50 of those machines, 1 in 200, the program no longer starts. A report about
it reaches the publisher six hours after the update, because somebody has to start the program.
The program itself asks for updates, so a copy that no longer starts never fetches the repair.
Everything here is a model, not a measurement. Change the numbers at the top and run it again.
"""
import random

COPIES, BROKEN, LAG, REACT, FIX = 10_000, 50, 6, 2, 48     # the last three in hours
SEED = 14                                                  # a middling run, see typical()


def next_check(asks, since):
    """The first daily check at or after a given hour."""
    return asks + 24 * max(0, -(-(since - asks) // 24))


class Fleet:
    def __init__(self, stages=(100,), step=48, reporting=0.1, seed=SEED):
        rng = random.Random(seed)
        self.asks = [rng.random() * 24 for _ in range(COPIES)]
        queue = list(range(COPIES))                        # place in the queue for this release
        rng.shuffle(queue)
        broken = rng.sample(range(COPIES), BROKEN)

        def opens(place):                                  # the hour this copy is first offered it
            for n, percent in enumerate(stages):
                if place < COPIES * percent / 100:
                    return n * step
            return float("inf")

        self.took = [next_check(a, opens(q)) if opens(q) < 1e9 else 1e9
                     for a, q in zip(self.asks, queue)]
        heard = [self.took[i] + LAG for i in broken
                 if self.took[i] < 1e9 and rng.random() < reporting]
        self.first = min(heard, default=None)
        self.stop = self.first + REACT if heard else 1e9   # the pointer goes back, or 0 percent
        self.fixed = self.stop + FIX if heard else 1e9     # 2.5.1 is published to everyone
        self.stage = stages[min(int(self.stop // step), len(stages) - 1)]
        self.broken = set(broken)

    def on_bad(self, hour, among=None):
        """Copies that have 2.5.0 at this hour. One that no longer starts can't ask for the repair."""
        n = 0
        for i in among if among is not None else range(COPIES):
            took_it = self.took[i] <= hour and self.took[i] < self.stop
            asks_again = self.fixed < 1e9 and i not in self.broken
            n += took_it and not (asks_again and next_check(self.asks[i], self.fixed) <= hour)
        return n


def opening():
    print("one pointer: hours since latest.json moved to 2.5.0")
    f = Fleet()
    f.stop = f.fixed = 1e9                                 # nobody reacts
    for h in (1, 6, 12, 24):
        print(f"  {h:2}   {f.on_bad(h):6,} copies updated   {f.on_bad(h, f.broken):2} no longer start")
    print(f"  first complaint after {f.first:.1f} hours, with {f.on_bad(f.first):,} copies updated")


def withdraw(f=None):
    f = f or Fleet()
    print("copies on 2.5.0")
    for what, h in (("when the pointer moves back", f.stop), ("a day later", f.stop + 24),
                    ("when 2.5.1 is published", f.fixed), ("a day after that", f.fixed + 24)):
        print(f"  hour {h:3.0f}  {what:28} {f.on_bad(h):6,}")


def typical(fleets=400):
    """The run shown is one of many. Where does it stand among them?"""
    firsts = sorted(Fleet(seed=n).first or 1e9 for n in range(fleets))
    print(f"first complaint over {fleets} runs: middle {firsts[fleets // 2]:.1f} hours, "
          f"tenth {firsts[fleets // 10]:.1f}, ninetieth {firsts[fleets * 9 // 10]:.1f}")


def overshoot(fleets=200):
    print("1, 5, 25, then 100 percent, stopped two hours after the first automatic report")
    for step in (6, 12, 24, 48):
        runs = [Fleet((1, 5, 25, 100), step, reporting=0.8, seed=n) for n in range(fleets)]
        took = sorted(sum(t < f.stop for t in f.took) for f in runs)
        stage = sorted(f.stage for f in runs)
        print(f"  next stage after {step:2} hours: stopped at {stage[fleets // 2]:3}%, "
              f"{took[fleets // 2]:6,} copies took it (middle of {fleets} runs)")


if __name__ == "__main__":
    opening()
    withdraw()
    typical()
    overshoot()
