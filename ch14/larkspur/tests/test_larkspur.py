"""Runs Larkspur from the outside, as a customer would.

LARKSPUR says which copy to run. While you develop it is the source folder. The pipeline
sets it to the finished zip, so that the same tests judge the file that customers get.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROGRAM = os.environ.get("LARKSPUR", str(Path(__file__).parents[1] / "src"))


def larkspur(*arguments: str) -> subprocess.CompletedProcess:
    command = [sys.executable, PROGRAM, *arguments]
    return subprocess.run(command, capture_output=True, text=True)


class LarkspurTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_says_exactly_which_build_it_is(self):
        self.assertRegex(larkspur("--version").stdout,
                         r"^larkspur \d+\.\d+\.\d+ \(commit \S+, build \S+\)$")

    def test_finds_the_same_bytes_under_two_names(self):
        for name, content in (("a.txt", "same"), ("b.txt", "same"), ("c.txt", "else")):
            (self.folder / name).write_text(content)
        output = larkspur(str(self.folder)).stdout
        self.assertIn("a.txt", output)
        self.assertIn("b.txt", output)
        self.assertNotIn("c.txt", output)         # as long as the others, but different

    def test_says_so_when_there_is_nothing_to_find(self):
        (self.folder / "only.txt").write_text("one of a kind")
        self.assertEqual(larkspur(str(self.folder)).stdout.strip(), "no duplicates")

    def test_refuses_a_folder_that_is_not_there(self):
        answer = larkspur(str(self.folder / "missing"))
        self.assertEqual(answer.returncode, 2)
        self.assertIn("is not a folder", answer.stderr)


if __name__ == "__main__":
    unittest.main()
