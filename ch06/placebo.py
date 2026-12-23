"""2.5.0 crashes more than 2.4.1 did. Is that the new code, or is it the updating?

On one Monday, three groups of 10,000 copies: one gets 2.5.0, one gets the old code again under a higher
number, one is left alone. Two effects are built in, and both are assumptions, not findings: fewer copies
are used on a Sunday, and any update doubles a copy's crashes on its first day, whatever is in it.
"""
import random
import statistics

GROUP = 10_000
SUNDAY, MONDAY = 0.010, 0.015                              # share of copies that crash on such a day
UPDATED = 2                                                # times as many on the day of an update


def crashed(rate, rng):
    """Copies that crashed, per 1,000, in one group."""
    return sum(rng.random() < rate for _ in range(GROUP)) * 1_000 / GROUP


def monday(fault, seed):
    rng = random.Random(seed)
    return {"2.5.0 on its first day": crashed(MONDAY * UPDATED + fault, rng),
            "the same copies the day before": crashed(SUNDAY, rng),
            "copies that were left alone": crashed(MONDAY, rng),
            "copies given the old code again": crashed(MONDAY * UPDATED, rng)}


def main(runs=101):
    fine = [monday(0, seed) for seed in range(runs)]
    faulty = [monday(0.01, seed) for seed in range(runs)]
    middle = lambda some, group: statistics.median(run[group] for run in some)
    print("crashes per 1,000 copies            2.5.0 is fine    2.5.0 has a fault")
    for group in fine[0]:
        print(f"  {group:32} {middle(fine, group):10.0f} {middle(faulty, group):18.0f}")
    gaps = [run["2.5.0 on its first day"] - run["copies given the old code again"] for run in fine]
    print(f"\nmiddle of {runs} runs. When 2.5.0 is fine, one run puts it "
          f"{min(gaps):.0f} to {max(gaps):+.0f} away from the old code, by chance")
    print(f"  nine runs in ten are within {sorted(abs(g) for g in gaps)[runs * 9 // 10]:.0f}")


if __name__ == "__main__":
    main()
