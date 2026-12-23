"""The method of the chapter, applied to a pipeline that uses none of its tools.

Larkspur is sold through dealers. There is an FTP server, a table that installed copies ask for the
newest version, a customer portal and a mailing list. Two orders of the same work are stopped after
every step, looked at from outside, and then run once more from the start.
Usage: python dealers.py
"""
import sqlite3


class World:
    """Everything outside the build machine. Release 2.4.0 is out, whole, and announced."""

    def __init__(self):
        self.tags = {"v2.4.0"}
        self.ftp = {"setup.exe": "2.4.0", "2.4.0/setup.exe": "2.4.0", "2.4.0/parts.json": "2.4.0"}
        self.portal = {"parts.json": "2.4.0"}
        self.mails = ["2.4.0"]
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE newest (product TEXT PRIMARY KEY, version TEXT)")
        self.db.execute("INSERT INTO newest VALUES ('larkspur', '2.4.0')")

    def newest(self):
        return self.db.execute("SELECT version FROM newest WHERE product = 'larkspur'").fetchone()[0]


# The script as it was found: five steps in the order in which they were once added.

def push_tag(w): w.tags.add("v2.4.1")
def replace_setup(w): w.ftp["setup.exe"] = "2.4.1"
def set_row(w): w.db.execute("UPDATE newest SET version = '2.4.1' WHERE product = 'larkspur'")
def send_mail(w): w.mails.append("2.4.1")
def replace_parts(w): w.portal["parts.json"] = "2.4.1"


def found_looks_like(w):
    """What a dealer who takes the installer and the parts list has in hand."""
    return {w.ftp["setup.exe"], w.portal["parts.json"]}


# The same work after asking the questions.

def upload_folder(w):
    for name in ("setup.exe", "parts.json"):
        w.ftp[f"2.4.1/{name}"] = "2.4.1"


def move_row(w):
    """Only from the version we expect, so a second run, or a later release, changes nothing."""
    w.db.execute("UPDATE newest SET version = '2.4.1' WHERE product = 'larkspur' AND version = '2.4.0'")


def send_mail_once(w):
    if "2.4.1" not in w.mails:              # the mailing service keeps a list of what it has sent
        w.mails.append("2.4.1")


def rebuilt_looks_like(w):
    """Dealers and installed copies both start from the row, and the row names a folder."""
    return {w.ftp[f"{w.newest()}/{name}"] for name in ("setup.exe", "parts.json")}


ORDERS = {"as found": ([push_tag, replace_setup, set_row, send_mail, replace_parts], found_looks_like),
          "rebuilt": ([upload_folder, push_tag, move_row, send_mail_once], rebuilt_looks_like)}


def describe(versions):
    return f"whole {min(versions)}" if len(versions) == 1 else "mixed"


def survey(steps, looks_like):
    """Stop after 0, 1, 2 ... steps. Yield what is visible then, and what one more full run leads to."""
    for done in range(len(steps) + 1):
        w = World()
        for step in steps[:done]:
            step(w)
        seen, told = describe(looks_like(w)), len(w.mails) - 1
        for step in steps:
            step(w)
        yield (steps[done - 1].__name__ if done else "nothing", seen, told,
               describe(looks_like(w)), len(w.mails) - 1)


if __name__ == "__main__":
    for title, (steps, looks_like) in ORDERS.items():
        print(f"{title:22} dealers get     mails   after one more run")
        for name, seen, told, then, mails in survey(steps, looks_like):
            print(f"  {name:20} {seen:15} {told}       {then}, {mails} mail{'s' * (mails != 1)}")

    w = World()
    for attempt in (1, 2):
        changed = w.db.execute("UPDATE newest SET version = '2.4.1' "
                               "WHERE product = 'larkspur' AND version = '2.4.0'").rowcount
        print(f"attempt {attempt}: {changed} row changed, newest is {w.newest()}")
