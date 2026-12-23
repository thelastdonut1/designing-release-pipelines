"""The look from outside, after publishing: it waits for caches, and undoes nothing."""
import unittest

from practice import INDEX, new_practice

FINE = "\n  look      a stranger gets 3 files, all as signed, and the zip runs\n"
OUT = "2.4.1 is out all the same, and somebody may have it, so don't delete it."


class LookTest(unittest.TestCase):
    def test_a_cache_that_shows_the_old_index_for_a_while(self):
        practice = new_practice(self, "2.4.0")
        practice.pipeline("release", "2.4.0")
        practice.commit("2.4.1")
        said = practice.pipeline("release", "2.4.1", trouble="late:2")
        self.assertIn("look      not yet: the public index.json doesn't name this", said)
        self.assertIn(FINE, said)

    def test_a_cache_that_never_lets_go(self):
        practice = new_practice(self, "2.4.1")
        said = practice.pipeline("release", "2.4.1", "--patience", "1",
                                 trouble="late:99", code=1)
        self.assertIn("STOPPED  look: the bucket answered 404 NoSuchKey: index.json", said)
        self.assertIn(OUT, said)
        self.assertIn(FINE, practice.pipeline("release", "2.4.1"))      # after the repair
        self.assertEqual(practice.store.newest(INDEX)[0], 1)        # and nothing undone

    def test_a_file_that_was_damaged_on_the_way(self):
        practice = new_practice(self, "2.4.1")
        practice.pipeline("release", "2.4.1", "--until", "publish")
        damaged = next((practice.work / "bucket").glob("*.zip.versions"))
        (damaged / "1").write_bytes(b"PK")
        said = practice.pipeline("release", "2.4.1", "--patience", "0", code=1)
        self.assertIn("is not the released file", said)
        self.assertIn(OUT, said)
        self.assertEqual(practice.store.newest(INDEX)[0], 1)


if __name__ == "__main__":
    unittest.main()
