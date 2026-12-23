"""Start the publisher from different points and see where it ends.

Usage: python starting_points.py [--more]      (--more adds the points that the book doesn't print)
"""
import sys
from pathlib import Path
from clients import dist
from publish import Refused, Repo, digest, publish
from stand_in import GitHub, serve

TAG, COMMIT = "v2.4.1", "a" * 40            # the tag is pushed before the run begins, and starts it


def run(title, prepare, **options):
    github = GitHub(**options)
    server = serve(github)
    github.base, github.tags[TAG] = f"http://127.0.0.1:{server.server_port}", COMMIT
    repo = Repo(github.base, "larkspur/larkspur", "dummy", patience=5, commit=COMMIT)
    with dist() as folder:
        files = {p.name: p for p in sorted(Path(folder).glob("larkspur-*"))}
        prepare(repo, github, files)
        writes = github.writes
        try:
            publish(repo, TAG, files, 4711, wait=0.1 if not options else 1)
            latest = github.releases[github.latest]["tag_name"]
            said = "published" + (f", {latest} stays the latest" if latest != TAG else "")
        except Refused as error:
            said = f"stopped: {str(error).replace(github.base, '')}"
        print(f"{title:31} {github.writes - writes} writes  {said}")
    server.shutdown()


def half(repo, github, files):
    repo.create(TAG, 4711)
    for name in list(files)[:3]:
        repo.upload(101, name, files[name])


def wrong_bytes(repo, github, files):
    half(repo, github, files)
    github.releases[101]["assets"][0]["digest"] = "sha256:" + "0" * 64


def extra(repo, github, files):
    half(repo, github, files)
    github.attach(github.releases[101], "larkspur-2.4.1-debug.log", b"left over")


def overtaken(repo, github, files):
    half(repo, github, files)
    github.create({"tag_name": "v2.5.0", "draft": False, "body": "meanwhile"})


def stranger(repo, github, files):
    github.create({"tag_name": TAG, "draft": False, "body": "by hand"})


def many(repo, github, files):
    half(repo, github, files)
    for number in range(250):               # more than the server gives on one page
        github.create({"tag_name": f"v1.{number}.0", "draft": False, "body": "long ago"})


def two_of_ours(repo, github, files):
    publish(repo, TAG, files, 4711)
    repo.create(TAG, 4711)                  # a request that got through long after we had given up on it


def moved(repo, github, files):
    half(repo, github, files)
    github.tags[TAG] = "b" * 40


def no_tag(repo, github, files):
    del github.tags[TAG]


if __name__ == "__main__":
    run("nothing there", lambda *_: None)
    run("half a draft of ours", half)
    run("half a draft, one file damaged", wrong_bytes)
    run("already published by us", lambda repo, github, files: publish(repo, TAG, files, 4711))
    run("half a draft, and 2.5.0 is out", overtaken)
    run("a file we don't expect in it", extra)
    run("tag published by somebody else", stranger)
    if "--more" in sys.argv:
        run("a list that is half a second late", lambda *_: None, listing_lag=0.4)
        run("250 newer releases", many)
        run("published, and a stray draft", two_of_ours)
        run("the tag marks another commit", moved)
        run("nobody has pushed the tag", no_tag)
