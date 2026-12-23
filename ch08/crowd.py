"""100,000 copies ask for updates once an hour. When do the requests arrive?"""
import random
from collections import Counter

COPIES, HOUR = 100_000, 3600
random.seed(8)


def report(name: str, seconds) -> None:
    per_second = Counter(int(s) % HOUR for s in seconds)
    busiest = max(per_second.values())
    print(f"{name:34} busiest second {busiest:6,} requests, {HOUR - len(per_second):5,} seconds with none")


# The clocks of these computers are right to within a second or so.
report("at the top of the hour", (random.gauss(2, 1) for _ in range(COPIES)))
# Office computers are switched on around nine: average 9:00, give or take a quarter of an hour.
report("one hour after the program starts", (random.gauss(0, 900) for _ in range(COPIES)))
report("at a random moment in the hour", (random.uniform(0, HOUR) for _ in range(COPIES)))
