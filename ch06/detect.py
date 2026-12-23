"""How many copies must run a release before a rare failure shows up? Arithmetic, then a check."""
import math
import random


def copies_needed(rate, confidence):
    """Copies that must run it for this chance of at least one failure."""
    return math.ceil(math.log(1 - confidence) / math.log(1 - rate))


def chance_seen(rate, copies):
    return 1 - (1 - rate) ** copies


def rarest_seen(copies, reporting=1.0, confidence=0.95):
    """The rarest failure these copies will show, if this share of failures gets reported."""
    return (1 - (1 - confidence) ** (1 / copies)) / reporting


def simulate(rate, copies, trials=20_000, seed=6):
    """Skip from failure to failure instead of tossing a coin for every copy."""
    rng = random.Random(seed)
    first = lambda: math.ceil(math.log(1 - rng.random()) / math.log(1 - rate))
    return sum(first() <= copies for _ in range(trials)) / trials


def table():
    print("  fails on      50%      95%      99%")
    for one_in in (100, 1_000, 10_000):
        n50, n95, n99 = (copies_needed(1 / one_in, c) for c in (0.5, 0.95, 0.99))
        print(f"  1 in {one_in:<6,} {n50:6,}   {n95:6,}   {n99:6,}")
    print(f"  checked by simulation, 1 in 1,000 with 2,995 copies: {simulate(1 / 1_000, 2_995):.1%}")


def stages(fleet=10_000):
    print(f"\nwhat each stage of a rollout to {fleet:,} copies will show, 19 times in 20")
    print("  stage  copies   8 in 10 machines report    1 in 10 people write in")
    for percent in (1, 5, 25, 100):
        n = fleet * percent // 100
        auto, people = rarest_seen(n, 0.8), rarest_seen(n, 0.1)
        print(f"  {percent:3}%   {n:6,}   1 machine in {1 / auto:<10,.0f}   "
              f"1 machine in {1 / people:<8,.0f}")


def in_the_fleet(reporting, trials=20_000, seed=6):
    """The same question put to the model fleet: 50 broken copies among 10,000, 500 of them first."""
    rng = random.Random(seed)
    heard = 0
    for _ in range(trials):
        places = rng.sample(range(10_000), 50)             # where the broken copies stand in the queue
        heard += any(p < 500 and rng.random() < reporting for p in places)
    return heard / trials


def one_stage(fault=1 / 200, copies=500):
    print("a fault on 1 machine in 200, and a stage of 500 copies")
    cases = (("every failure is reported", 1.0), ("8 machines in 10 report", 0.8),
             ("1 person in 10 writes in", 0.1))
    for who, share in cases:
        rate = fault * share
        print(f"  {who:27} 1 in {1 / rate:<6,.0f} {chance_seen(rate, copies):4.0%}")
    print("the same, counted in 20,000 rollouts to the model fleet: "
          + ", ".join(f"{in_the_fleet(share):.0%}" for _, share in cases))


def moments_and_machines(trials=4_000, seed=6):
    """3,000 machine-days, spent two ways, on two kinds of rare."""
    rng = random.Random(seed)
    ways = ((100, 30), (3_000, 1))
    print("\nchance of seeing the fault        100 machines, 30 days   3,000 machines, 1 day")
    for what, by_machine in (("once in 1,000 machine-days", False),
                             ("daily, on 1 machine in 1,000", True)):
        seen = []
        for machines, days in ways:
            draws = machines if by_machine else machines * days
            hits = sum(any(rng.random() < 1e-3 for _ in range(draws)) for _ in range(trials))
            seen.append(hits / trials)
        print(f"  {what:30} {seen[0]:12.0%} {seen[1]:23.0%}")


def more_of_the_same(base=0.001, worse=0.002, trials=2_000, seed=6):
    """Telling 0.2% from 0.1%: size per group for a 5% false alarm and 80% power, one-sided."""
    za, zb = 1.6449, 0.8416
    n = math.ceil((za + zb) ** 2 * (base * (1 - base) + worse * (1 - worse)) / (worse - base) ** 2)
    rng = random.Random(seed)

    def crashes(rate):
        """Count failures among n copies by jumping from one to the next."""
        k, at = 0, 0
        while True:
            at += math.ceil(math.log(1 - rng.random()) / math.log(1 - rate))
            if at > n:
                return k
            k += 1

    alarm = 0
    for _ in range(trials):
        old, new = crashes(base), crashes(worse)
        spread = math.sqrt(old + new) or 1
        alarm += (new - old) / spread > za
    print(f"\ntelling a crash rate of {worse:.1%} from the usual {base:.1%}: {n:,} copies on each "
          f"version\n  simulated chance of raising the alarm: {alarm / trials:.0%}")


if __name__ == "__main__":
    one_stage()
    table()
    stages()
    moments_and_machines()
    more_of_the_same()
