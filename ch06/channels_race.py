"""Six writers move one channel at the same time. Does the pointer always end on the last record?"""
import random
import tempfile
import threading

from channels import Channel, publish


def trial(writers=6, tries=12):
    with tempfile.TemporaryDirectory() as shelf:
        for n in range(8):
            publish(shelf, f"1.0.{n}")
        channel, won, lock = Channel(shelf, "stable"), [], threading.Lock()

        def writer():
            for _ in range(tries):
                seen = len(channel.history())
                try:
                    channel.move(f"1.0.{random.randrange(8)}", seen, "2026-01-01")
                    with lock:
                        won.append(seen + 1)
                except FileExistsError:
                    pass                                   # someone else took this move

        threads = [threading.Thread(target=writer) for _ in range(writers)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        log = channel.history()
        numbers = list(range(1, len(log) + 1))
        return channel.now() == log[-1] and [r["move"] for r in log] == numbers == sorted(won)


if __name__ == "__main__":
    results = [trial() for _ in range(60)]
    print(f"{sum(results)} of {len(results)} trials ended with pointer and log in agreement")
