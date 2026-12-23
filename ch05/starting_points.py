"""Start the publisher from different points and see where it ends. Usage: python starting_points.py"""
from pathlib import Path
from clients import dist
from publish import Refused, Repo, digest, publish
from stand_in import GitHub, serve


def run(title, prepare):
    github = GitHub()
    server = serve(github)
    github.base = f"http://127.0.0.1:{server.server_port}"
    repo = Repo(github.base, "larkspur/larkspur", "dummy", patience=5)
    with dist() as folder:
        files = {p.name: p for p in sorted(Path(folder).glob("larkspur-*"))}
        prepare(repo, github, files)
        writes = github.writes
        try:
            publish(repo, "v2.4.1", files, 4711, wait=0.1)
            said = "published"
        except Refused as error:
            said = f"stopped: {error}"
        print(f"{title:31} {github.writes - writes} writes  {said}")
    server.shutdown()


def half(repo, github, files):
    repo.create("v2.4.1", 4711)
    for name in list(files)[:3]:
        repo.upload(101, name, files[name])


def wrong_bytes(repo, github, files):
    half(repo, github, files)
    github.releases[101]["assets"][0]["digest"] = "sha256:" + "0" * 64


def extra(repo, github, files):
    half(repo, github, files)
    github.attach(github.releases[101], "larkspur-2.4.1-debug.log", b"left over")


def stranger(repo, github, files):
    github.create({"tag_name": "v2.4.1", "draft": False, "body": "by hand"})


if __name__ == "__main__":
    run("nothing there", lambda *_: None)
    run("half a draft of ours", half)
    run("half a draft, one file damaged", wrong_bytes)
    run("already published by us", lambda repo, github, files: publish(repo, "v2.4.1", files, 4711))
    run("a file we don't expect in it", extra)
    run("tag published by somebody else", stranger)
