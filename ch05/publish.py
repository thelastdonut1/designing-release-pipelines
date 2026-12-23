"""Publish a release so that it can be interrupted anywhere and simply run again.

Usage: python publish.py API_URL OWNER/REPO TAG RUN_ID FOLDER      (token in GITHUB_TOKEN)
Standard library only.
"""
import hashlib, http.client, json, os, random, sys, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import quote


class Unknown(Exception):
    """No answer, or an answer that doesn't say what happened."""


class Refused(Exception):
    """A clear no. Trying again won't help."""


def until(done, act, tries=5, wait=1.0):
    """Look; act only if needed; look again. What act() returns is ignored."""
    for attempt in range(tries):
        try:
            if found := done():
                return found
            act()
        except Unknown:
            time.sleep(wait * 2 ** attempt * random.uniform(0.5, 1))
        except Refused:
            if found := done():             # refused by our own earlier attempt
                return found
            raise
    if found := done():
        return found
    raise Unknown(f"gave up after {tries} attempts")


def publish(repo, tag, files, run, **patience):
    """files maps each expected file name to a local path."""
    release = until(lambda: repo.mine(tag, run), lambda: repo.create(tag, run), **patience)
    number = release["id"]
    if release["draft"]:                    # never touch the files of a public release
        for name, path in files.items():
            until(lambda: repo.has(number, name, path),
                  lambda: repo.upload(number, name, path), **patience)
    until(lambda: repo.complete(number, files), lambda: None, **patience)
    until(lambda: repo.is_public(number), lambda: repo.make_public(number), **patience)


class Repo:
    """The few GitHub requests that a release needs."""

    def __init__(self, api, name, token, patience=60):
        self.root, self.token = f"{api}/repos/{name}/releases", token
        self.patience = patience            # seconds of silence before we stop waiting

    def call(self, method, url, data=None, kind="application/json"):
        request = urllib.request.Request(url, data, method=method, headers={
            "Authorization": f"Bearer {self.token}", "Content-Type": kind})
        try:
            with urllib.request.urlopen(request, timeout=self.patience) as reply:
                text = reply.read()
        except urllib.error.HTTPError as error:
            if error.code == 429 or error.code >= 500 or not_now(error):
                raise Unknown(f"{method} {url}: {error.code}") from error
            raise Refused(f"{method} {url}: {error.code}") from error
        except (OSError, http.client.HTTPException) as error:   # reset, timed out, cut short
            raise Unknown(f"{method} {url}: {error}") from error
        return json.loads(text) if text else None

    def get(self, release_id):
        return self.call("GET", f"{self.root}/{release_id}")

    def mine(self, tag, run):
        """The release this run made earlier, if any. The mark in the notes is how we know."""
        same_tag = [r for r in self.call("GET", f"{self.root}?per_page=100") if r["tag_name"] == tag]
        for r in same_tag:
            if mark(run) in (r["body"] or ""):
                return r
        if any(not r["draft"] for r in same_tag):
            raise Refused(f"{tag} is public and not ours")

    def create(self, tag, run):
        self.call("POST", self.root, json.dumps(
            {"tag_name": tag, "name": tag, "draft": True, "body": mark(run)}).encode())

    def assets(self, release_id):
        return {a["name"]: a for a in self.get(release_id)["assets"]}

    def has(self, release_id, name, path):
        return self.assets(release_id).get(name, {}).get("digest") == digest(path)

    def upload(self, release_id, name, path):
        if old := self.assets(release_id).get(name):    # an earlier attempt left something else
            self.call("DELETE", f"{self.root}/assets/{old['id']}")
        url = self.get(release_id)["upload_url"].partition("{")[0]
        self.call("POST", f"{url}?name={quote(name)}", Path(path).read_bytes(),
                  "application/octet-stream")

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

    def make_public(self, release_id):
        self.call("PATCH", f"{self.root}/{release_id}", b'{"draft": false}')


def not_now(error):
    """GitHub also answers 403 when somebody sends too much too fast. That one passes."""
    return error.code == 403 and ("Retry-After" in error.headers
                                  or error.headers.get("X-RateLimit-Remaining") == "0"
                                  or b"rate limit" in error.read())


def mark(run):
    return f"<!-- published by run {run} -->"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


if __name__ == "__main__":
    api, name, tag, run, folder = sys.argv[1:]
    files = {p.name: p for p in sorted(Path(folder).iterdir()) if not p.name.startswith(".")}
    publish(Repo(api, name, os.environ.get("GITHUB_TOKEN", "")), tag, files, run)
    print(f"{tag} is public with {len(files)} files")
