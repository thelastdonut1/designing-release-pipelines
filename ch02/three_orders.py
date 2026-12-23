"""When should the public tag appear? Three orders, three accidents, and what each one leaves behind.

    python three_orders.py         needs git on the PATH, works in a temporary folder

The server is a real git repository. The package registry and the release page are folders that follow
the rules of the real ones: a registry never accepts a version twice, and a release page creates the
tag if it is missing but keeps an existing tag, wherever it points.
"""
import os, subprocess, tempfile
from pathlib import Path

ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com"}
TAG = "v2.4.1"


class Accident(Exception):
    pass


def git(where: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=where, env=ENV, capture_output=True, text=True)
    if done.returncode:
        raise Accident("git refused: " + args[0])
    return done.stdout.strip()


class World:
    def __init__(self, root: Path, accident: str):
        self.accident = accident
        self.registry, self.page = {}, {}                  # name -> commit the files were built from
        git(root, "init", "-q", "--bare", "-b", "main", "server")
        git(root, "clone", "-q", "server", "work")
        self.server, self.work = root / "server", root / "work"
        self.older = self.commit("older work")
        self.head = self.commit("the code we mean to release")
        git(self.work, "push", "-q", "origin", "main")
        if accident == "old tag in the way":
            git(self.work, "push", "-q", "origin", f"{self.older}:refs/tags/{TAG}")

    def commit(self, message: str) -> str:
        git(self.work, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.work, "rev-parse", "HEAD")

    def push_tag(self) -> None:
        git(self.work, "push", "-q", "origin", f"{self.head}:refs/tags/{TAG}")

    def build(self) -> str:
        if self.accident == "build breaks":
            raise Accident("build failed")
        return self.head

    def to_registry(self, built_from: str) -> None:
        if TAG in self.registry:
            raise Accident("registry: that version is taken")
        self.registry[TAG] = built_from

    def to_page(self, built_from: str, tag_must_exist: bool = False) -> None:
        if self.accident == "dies half way":
            raise Accident("network dropped")
        if not self.tag():
            if tag_must_exist:
                raise Accident("no such tag")
            git(self.server, "update-ref", f"refs/tags/{TAG}", built_from)
        self.page[TAG] = built_from                        # an existing tag is kept as it is

    def tag(self) -> str:
        return git(self.server, "for-each-ref", "--format=%(objectname)", f"refs/tags/{TAG}")

    def outside(self) -> str:
        """What somebody outside can see."""
        if not (self.registry or self.page):
            tagged_for_nothing = self.tag() and self.accident != "old tag in the way"
            return "a tag, no files" if tagged_for_nothing else "nothing new"
        tag = {"": "no tag", self.head: "right tag"}.get(self.tag(), "WRONG tag")
        return ("all files, " if self.registry and self.page else "half, ") + tag


def tag_first(w: World) -> None:
    w.push_tag()
    built = w.build()
    w.to_registry(built)
    w.to_page(built, tag_must_exist=True)


def tag_last(w: World) -> None:
    if w.page:
        raise Accident("that release exists")
    built = w.build()
    w.to_registry(built)
    w.to_page(built)


def tag_between(w: World) -> None:
    if w.page:
        raise Accident("that release exists")
    built = w.build()
    w.push_tag()                                           # proven, and nothing public yet
    w.to_registry(built)
    w.to_page(built, tag_must_exist=True)


if __name__ == "__main__":
    orders = {"tag first": tag_first, "tag last": tag_last, "tag between": tag_between}
    print(f"{'':20}" + "".join(f"{name:23}" for name in orders).rstrip())
    for accident in ("no accident", "build breaks", "dies half way", "old tag in the way"):
        row = f"{accident:20}"
        for order in orders.values():
            with tempfile.TemporaryDirectory() as folder:
                world = World(Path(folder), accident)
                try:
                    order(world)
                except Accident:
                    pass
                row += f"{world.outside():23}"
        print(row.rstrip())
