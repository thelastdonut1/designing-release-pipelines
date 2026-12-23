"""Two machines release 2.4.1 from two different commits. Exactly one of them may win."""
import shutil
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from practice import new_practice

from pipeline.bucket import Store
from pipeline.common import sha256


class RaceTest(unittest.TestCase):
    def test_both_are_about_to_publish_and_one_wins(self):
        first, second = new_practice(self), new_practice(self)      # one key, two commits
        for name in ("work/signing-key.pem", "release-key.pub"):
            shutil.copy(first.folder / name, second.folder / name)
        first.commit("2.4.1", "as planned")
        second.commit("2.4.1", "with one more fix")

        with tempfile.TemporaryDirectory() as meeting_point:
            shared = ("--bucket", str(first.work / "bucket"), "release", "2.4.1")
            runs = [machine.start(*shared, trouble=f"together:{meeting_point}")
                    for machine in (first, second)]
            outputs = [run.communicate(timeout=120)[0] for run in runs]
        codes = [run.returncode for run in runs]
        self.assertEqual(sorted(codes), [0, 1], outputs)

        winner, loser = (outputs[codes.index(code)].splitlines() for code in (0, 1))
        self.assertIn("STOPPED  publish: another run published 2.4.1", loser[-1])
        self.assertEqual(first.store.newest("index.json")[0], 1, "one write to the index")
        self.assertIn(winner[0], first.pipeline("get", "beta"))     # its commit and build

    def test_the_bucket_lets_one_of_many_writers_through(self):
        with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(16) as pool:
            before = None
            for number in range(1, 31):
                start = threading.Barrier(16)

                def write(writer: int) -> bytes | None:
                    mine = f"version {number} by writer {writer}".encode()
                    start.wait()            # a Store of its own, like a process of its own
                    won = Store(Path(folder)).add_version("x", mine, before)
                    return mine if won else None
                wins = [mine for mine in pool.map(write, range(16)) if mine]
                self.assertEqual(len(wins), 1)
                self.assertEqual(Store(Path(folder)).newest("x"), (number, wins[0]))
                before = sha256(wins[0])


if __name__ == "__main__":
    unittest.main()
