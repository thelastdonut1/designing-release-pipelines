"""Kill the pipeline everywhere, give the same command again, and see what is out there."""
import json
import os
import random
import unittest
from concurrent.futures import ThreadPoolExecutor

from practice import new_practice

STEPS = ["check", "build", "test", "describe", "manifest", "sign", "upload", "verify",
         "publish", "look", "archive"]
DEAD = 86
KILLS = int(os.environ.get("EVERY_MOMENT") or 0)    # 1: once at every moment. 2: and again


def interrupted(practice) -> str:
    """The first step that the last run couldn't write down before it ended."""
    memory = practice.work / "runs/2.4.1/progress.json"
    done = json.loads(memory.read_bytes())["finished"] if memory.exists() else []
    return next((step for step in STEPS if step not in done), STEPS[-1])


def moments(practice, *until: str) -> int:
    """At how many moments could the next run be killed? We let a copy of it live."""
    with practice.twin() as twin:
        said = twin.pipeline("release", "2.4.1", *until, trouble="moment:0")
    return int(said.split()[-2])


class KillTest(unittest.TestCase):
    def assert_released_once(self, practice) -> None:
        """One release of 2.4.1: complete, written once, installable, with its evidence."""
        state = json.loads((practice.work / "runs/2.4.1/progress.json").read_bytes())
        self.assertEqual(list(state["finished"]), STEPS)
        prefix = f"releases/2.4.1/{state['build']}/"
        evidence = f"evidence/2.4.1/{state['build']}/"
        index = practice.index()
        self.assertEqual(list(index["releases"]), ["2.4.1"])
        self.assertEqual(index["releases"]["2.4.1"]["prefix"], prefix)
        self.assertEqual([(m["from"], m["to"]) for m in index["moves"]], [(None, "2.4.1")])

        files = {path.name for path in (practice.work / "runs/2.4.1/files").iterdir()}
        public = {name for name in files if not name.endswith(".test.json")}
        self.assertEqual((len(files), len(public)), (6, 5))
        keys = [prefix + name for name in public] + [
            evidence + name for name in files | {"progress.json", "release-key.pub"}]
        for key in keys + ["index.json"]:
            self.assertEqual(practice.store.newest(key)[0], 1, f"{key} has one version")
        self.assertIn(f"build {state['build']})", practice.pipeline("get", "beta"))

    def kill(self, practice, moment: int) -> None:
        practice.pipeline("release", "2.4.1", trouble=f"moment:{moment}", code=DEAD)

    def assert_the_same_command_finishes(self, practice, *killed_at: int) -> None:
        try:
            practice.pipeline("release", "2.4.1")
            self.assert_released_once(practice)
        except AssertionError as error:
            error.add_note(f"killed at moment {killed_at}")
            raise

    def test_once_in_every_step_of_one_release(self):
        practice = new_practice(self, "2.4.1")
        for step in STEPS:
            practice.pipeline("release", "2.4.1", trouble=f"forget:{step}", code=DEAD)
            with self.subTest(killed_in=step):
                public = practice.store.newest("index.json")[0] > 0
                self.assertEqual(public, step in ("publish", "look", "archive"))
        practice.pipeline("release", "2.4.1")
        self.assert_released_once(practice)

    def test_no_write_gets_an_answer_the_first_time(self):
        practice = new_practice(self, "2.4.1")
        practice.pipeline("release", "2.4.1", trouble="deaf")
        self.assert_released_once(practice)

    def test_promotion_killed_at_every_moment(self):
        practice, moment, code = new_practice(self, "2.4.1"), 0, DEAD
        practice.pipeline("release", "2.4.1")
        while code == DEAD:
            moment += 1
            process = practice.start("promote", "2.4.1", trouble=f"moment:{moment}")
            process.communicate()
            code = process.returncode
        self.assertEqual((code, moment > 3), (0, True))
        channels = practice.index()["channels"]
        self.assertEqual(channels, dict.fromkeys(["beta", "2.4", "stable"], "2.4.1"))
        self.assertEqual(len(practice.index()["moves"]), 3)

    @unittest.skipUnless(KILLS, "takes minutes")
    def test_killed_once_at_every_moment(self):
        untouched = new_practice(self, "2.4.1")

        def kill_at(moment: int) -> None:
            with untouched.twin() as practice:
                self.kill(practice, moment)
                self.assert_the_same_command_finishes(practice, moment)
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            count = len([*pool.map(kill_at, range(1, moments(untouched) + 1))])
        print(f"killed at {count} different moments, and finished every time")

    @unittest.skipUnless(KILLS == 2, "takes many minutes")
    def test_killed_again_after_every_moment(self):
        """The run after a kill repeats the step that was interrupted. It is killed at each
        moment of that repair, and at a few later moments, drawn at random."""
        untouched = new_practice(self, "2.4.1")

        def kill_twice(first: int) -> tuple[int, int]:
            with untouched.twin() as once:
                self.kill(once, first)
                repair = moments(once, "--until", interrupted(once))
                later = range(repair + 1, moments(once) + 1)
                drawn = random.Random(first).sample(later, min(2, len(later)))
                for second in [*range(1, repair + 1), *drawn]:
                    with once.twin() as twice:
                        self.kill(twice, second)
                        self.assert_the_same_command_finishes(twice, first, second)
            return repair, len(drawn)
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            counts = [*pool.map(kill_twice, range(1, moments(untouched) + 1))]
        repairs, later = (sum(column) for column in zip(*counts))
        print(f"killed again {repairs} times during the repair, and {later} times after "
              "it, and finished every time")


if __name__ == "__main__":
    unittest.main()
