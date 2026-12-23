"""Publish a release so that it can be interrupted anywhere and simply run again.

Usage: python publish.py FOLDER [--notes FILE] [--latest | --not-latest] [--prerelease]   (token in GITHUB_TOKEN)
  FOLDER         exactly the files that the release should have
  --notes        a text file with the release notes
  --latest       takes the mark "latest" even from another product in the repository
  --not-latest   leaves it alone. Without either, a release takes it from lower versions of its own product
  --prerelease   for a candidate. (A tag with something after the number, like v2.5.0-rc.1, is one without it.)
In a job that a tag has started it finds the rest by itself. Anywhere else, add
  --repo OWNER/REPO --tag v2.4.1 --run 4711      (a word that stays the same when you start it again)
Push the tag first. Without one GitHub would make it, on the newest commit of the default branch, so the
program looks for it before it publishes. In a job it also looks whether the tag still marks the job's commit.
Standard library only, Python 3.11 or later. Tried against stand_in.py, not against GitHub itself.
"""
import argparse, hashlib, http.client, json, os, random, re, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import quote


class Unknown(Exception):
    """No answer, or an answer that doesn't say what happened."""


class Refused(Exception):
    """A clear no. Trying again won't help."""


def until(done, act, tries=5, wait=1.0):
    """Look; act only if needed; look again. What act() returns is ignored."""
    refused = None
    for attempt in range(tries):
        try:
            if found := done():
                return found
            if refused:
                raise refused               # a clear no, and the goal isn't reached
            act()
            if found := done():
                return found
        except Unknown:
            pass                            # no answer: wait, then look
        except Refused as answer:
            if refused:
                raise
            refused = answer                # maybe by our own earlier try: wait, then look
        time.sleep(wait * 2 ** attempt * random.uniform(0.5, 1))
    if found := done():
        return found
    raise refused or Unknown(f"gave up after {tries} attempts")


def publish(repo, tag, files, run, **patience):
    """files maps each expected file name to a local path."""
    release = until(lambda: repo.mine(tag, run), lambda: repo.create(tag, run), **patience)
    number = release["id"]
    if release["draft"]:                    # never touch the files of a public release
        for name, path in files.items():
            until(lambda: repo.has(number, name, path),
                  lambda: repo.upload(number, name, path), **patience)
    until(lambda: repo.complete(number, files), lambda: None, **patience)
    until(lambda: repo.is_public(number), lambda: repo.make_public(number, tag), **patience)


class Repo:
    """The few GitHub requests that a release needs."""

    def __init__(self, api, name, token, patience=60, notes="", latest=None, prerelease=False, commit=None):
        self.root, self.token = f"{api}/repos/{name}", token
        self.patience = patience            # seconds of silence before we stop waiting
        self.notes, self.prerelease = notes, prerelease
        self.latest = False if prerelease else latest   # True or False, or None if nobody has said it
        self.commit = commit                # what the files were built from, if we know it

    def call(self, method, url, data=None, kind="application/json", size=None):
        request = urllib.request.Request(url, data, method=method, headers={"Content-Type": kind})
        request.add_unredirected_header("Authorization", f"Bearer {self.token}")    # for this server only
        if size is not None:                # an open file, sent piece by piece
            request.add_header("Content-Length", str(size))
        try:
            with urllib.request.urlopen(request, timeout=self.patience) as reply:
                text = reply.read()
            return json.loads(text) if text else None
        except urllib.error.HTTPError as error:
            problem = f"{method} {url}: {error.code} {message(error)}"
            if error.code >= 500:
                raise Unknown(problem) from error
            if error.code == 429 or error.code == 403 and "rate limit" in problem:
                time.sleep(asked_to_wait(error.headers))
                raise Unknown(problem) from error
            raise Refused(problem) from error
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise Unknown(f"{method} {url}: {error}") from error    # reset, timed out, cut short, not JSON

    def get(self, release_id):
        return self.call("GET", f"{self.root}/releases/{release_id}")

    def releases(self):
        """All of them, drafts too. They come in pages."""
        found, page = [], 1
        while some := self.call("GET", f"{self.root}/releases?per_page=100&page={page}"):
            found, page = found + some, page + 1
        return found

    def mine(self, tag, run):
        """The release this run made earlier, if any. The mark in the notes is how we know."""
        same_tag = [r for r in self.releases() if r["tag_name"] == tag]
        ours = [r for r in same_tag if mark(run) in (r["body"] or "")]
        if any(not r["draft"] for r in same_tag if r not in ours):
            raise Refused(f"{tag} is public and not ours")
        return min(ours, key=lambda r: (r["draft"], r["id"]), default=None)     # the public one, or the oldest

    def create(self, tag, run):
        self.call("POST", f"{self.root}/releases", json.dumps(
            {"tag_name": tag, "name": tag, "draft": True, "prerelease": self.prerelease,
             "body": f"{self.notes}\n\n{mark(run)}".strip()}).encode())

    def assets(self, release_id):
        return {a["name"]: a for a in self.get(release_id)["assets"]}

    def has(self, release_id, name, path):
        return self.assets(release_id).get(name, {}).get("digest") == digest(path)

    def upload(self, release_id, name, path):
        if old := self.assets(release_id).get(name):    # an earlier attempt left something else
            self.call("DELETE", f"{self.root}/releases/assets/{old['id']}")
        url = self.get(release_id)["upload_url"].partition("{")[0]
        with open(path, "rb") as file:
            self.call("POST", f"{url}?name={quote(name)}", file, "application/octet-stream",
                      size=os.path.getsize(path))

    def complete(self, release_id, files):
        """Exactly the expected files, with exactly the expected bytes, or stop."""
        there = {name: a["digest"] for name, a in self.assets(release_id).items()}
        wanted = {name: digest(path) for name, path in files.items()}
        if there != wanted:
            wrong = sorted(set(there.items()) ^ set(wanted.items()))
            raise Refused(f"not publishing: {', '.join(sorted({name for name, _ in wrong}))}")
        return True

    def is_public(self, release_id):
        return not self.get(release_id)["draft"]

    def make_public(self, release_id, tag):
        there = self.call("GET", f"{self.root}/commits/tags/{quote(tag)}")["sha"]   # refused if there is no tag
        if self.commit and there != self.commit:
            raise Refused(f"not publishing: {tag} marks {there} now, and the files are from {self.commit}")
        now = self.latest_tag()
        other = bool(now) and product(now) != product(tag)
        if other and self.latest is None:
            print(f"{now} stays the latest. It is another product: say --latest or --not-latest", flush=True)
        latest = self.latest if other else self.latest is not False and version(tag) >= version(now)    # never back
        change = {"draft": False, "make_latest": "true" if latest else "false"}
        self.call("PATCH", f"{self.root}/releases/{release_id}", json.dumps(change).encode())

    def latest_tag(self):
        try:
            return self.call("GET", f"{self.root}/releases/latest")["tag_name"]
        except Refused:                     # 404: there is none yet
            return ""


def message(error):
    """What the server says about its refusal, for whoever reads the log."""
    try:
        return " ".join(error.read().decode("utf-8", "replace").split())[:300]
    except (OSError, http.client.HTTPException):
        return ""


def asked_to_wait(headers):
    """For how many seconds the server wants no more requests. GitHub asks for a minute if it names no time."""
    named = headers.get("Retry-After") or ""
    seconds = int(named) if re.fullmatch("[0-9]{1,6}", named) else 60
    print(f"too many requests, waiting {seconds} s", flush=True)
    return seconds


def product(tag):
    """What stands before the number: viewer/ in viewer/v2.4.1, and nothing in v2.4.1 or 2.4.1."""
    folder, _, name = tag.rpartition("/")
    return folder, re.split(r"v?\d", name, maxsplit=1)[0]


def version(tag):
    return [int(number) for number in re.findall(r"\d+", tag.rpartition("/")[2])[:3]]


def is_candidate(tag):
    """Something after the number, as in v2.5.0-rc.1 or v2.5.0rc1. A plus sign only begins a remark."""
    return bool(re.search(r"\d+(\.\d+)+[^\d.+]", tag.rpartition("/")[2]))


def mark(run):
    return f"<!-- published by run {run} -->"


def digest(path):
    with open(path, "rb") as file:
        return "sha256:" + hashlib.file_digest(file, "sha256").hexdigest()


def main():
    given = os.environ.get
    ask = argparse.ArgumentParser(description="Publish a folder as a GitHub release.")
    ask.add_argument("folder", type=Path)
    ask.add_argument("--notes", type=Path)
    ask.add_argument("--latest", action="store_const", const=True)
    ask.add_argument("--not-latest", dest="latest", action="store_const", const=False)
    ask.add_argument("--prerelease", action="store_true")
    tag = given("GITHUB_REF_NAME") if given("GITHUB_REF_TYPE") == "tag" else None       # and not a branch
    for name, value in (("--repo", given("GITHUB_REPOSITORY")), ("--tag", tag), ("--run", given("GITHUB_RUN_ID"))):
        ask.add_argument(name, default=value, required=not value)
    ask.add_argument("--api", default=given("GITHUB_API_URL", "https://api.github.com"))
    o = ask.parse_args()
    files = {p.name: p for p in sorted(o.folder.iterdir()) if not p.name.startswith(".")}
    odd = [name for name, path in files.items()
           if path.is_dir() or not re.fullmatch(r"[\w+-]+(\.[\w+-]+)*", name, re.ASCII)]
    if not files or odd:
        raise SystemExit(f"folders, or names that GitHub would change: {odd}" if odd else f"{o.folder} is empty")
    repo = Repo(o.api, o.repo, given("GITHUB_TOKEN", ""), latest=o.latest,
                prerelease=o.prerelease or is_candidate(o.tag), commit=given("GITHUB_SHA") if tag == o.tag else None,
                notes=o.notes.read_text(encoding="utf-8") if o.notes else "")
    try:
        publish(repo, o.tag, files, o.run, wait=4)      # a server may be away for a minute or two
    except (Refused, Unknown) as error:
        raise SystemExit(f"{o.tag}: {error}")
    print(f"{o.tag} is public with {len(files)} files" + ", as a pre-release" * repo.prerelease)


if __name__ == "__main__":
    main()
