"""Once a year: does the spare key still work, and does the program believe it?

    python spare_key.py path/to/minisign

Take the spare key out of its safe, sign a test list with it, and let the check that is built into the program read it. Here the
keys are made on the spot. For your own, sign with `minisign -S -s <the spare key's file> -m SHA256SUMS`, which asks for its password.
"""
import tempfile
from pathlib import Path

from signed_list import check, new_keys, publish


def program_accepts(folder: Path, name: str, built_in: list[str]) -> str:
    """What an installed copy does: any key that it was built with will do."""
    answers = [check(folder, name, key) for key in built_in]
    return "accepted" if "accepted" in answers else answers[0]


if __name__ == "__main__":
    work = Path(tempfile.mkdtemp())
    in_use, spare = new_keys(work / "in use"), new_keys(work / "spare")
    for key, folder in (("in use", work / "first"), ("spare", work / "second")):
        folder.mkdir()
        (folder / "test.txt").write_text("a test, not a release\n")
        publish(folder, work / key, "test")
    for what, folder, built_in in (("signed with the key in use", "first", [in_use, spare]),
                                   ("signed with the spare key", "second", [in_use, spare]),
                                   ("the spare key was never built in", "second", [in_use])):
        print(f"{what:34}{program_accepts(work / folder, 'test.txt', built_in)}")
