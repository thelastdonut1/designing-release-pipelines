"""A stand-in for the part of GitHub's API that publishes releases. Standard library only.

It follows the documented rules that matter here: drafts don't show up when you look a release up by
tag, publishing creates the tag if there is none, deleting a release leaves the tag, lists come in pages,
and a second file with the same name is refused. It can also misbehave on request:

  "request lost"  the connection drops before anything happens
  "reply lost"    the work is done, then the connection drops
  "bad gateway"   the work is done, then the caller is told 502
  "hangs"         the work is done, the connection stays open, and no answer ever comes
  "late"          the request is held for two seconds, then done; the caller has long given up

Real programs talk to it as if it were GitHub. Nothing here leaves this machine.
"""
import hashlib, json, re, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

REPO = "/repos/larkspur/larkspur"
NEWEST = "0" * 39 + "1"                     # the newest commit of the default branch


class GitHub:
    """What the server remembers, and what it does with one request."""

    def __init__(self, trouble=None, listing_lag=0.0, slow=None):
        self.trouble = trouble or (lambda nth_write, request: None)
        self.listing_lag = listing_lag      # seconds until a new draft shows up in listings
        self.slow = slow                    # (text in the request, seconds to wait before doing it)
        self.releases, self.tags, self.latest = {}, {}, None
        self.stored = {}                    # the bytes of every file, by its ID
        self.log, self.writes, self.last_id = [], 0, 100
        self.published_with = []            # number of files at the moment a release went public
        self.lock, self.base = threading.Lock(), ""

    def new_id(self):
        self.last_id += 1
        return self.last_id

    def view(self, r):
        url = f"{self.base}{REPO}/releases/{r['id']}"
        return {**{k: r[k] for k in ("id", "tag_name", "name", "body", "draft", "prerelease", "assets")},
                "target_commitish": "main", "url": url,
                "html_url": f"https://github.example/larkspur/releases/tag/{r['tag_name']}",
                "upload_url": url + "/assets{?name,label}"}

    def listed(self):
        cutoff = time.monotonic() - self.listing_lag
        return [r for r in reversed(self.releases.values()) if r["born"] <= cutoff]

    def handle(self, method, path, query, body):
        """Return (status, reply). Called under the lock, so each request is atomic."""
        if path == "/graphql" and b"RepositoryReleaseByTag" in body:        # gh looks for a draft
            tag = json.loads(body)["variables"]["tagName"]
            r = next((r for r in self.listed() if r["tag_name"] == tag), None)
            found = r and {"databaseId": r["id"], "isDraft": r["draft"]}
            return 200, {"data": {"repository": {"release": found}}}
        if path == "/graphql":              # action-gh-release lists the recent releases
            nodes = [{"databaseId": r["id"], "tagName": r["tag_name"]} for r in self.listed()]
            page = {"nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None}}
            return 200, {"data": {"repository": {"releases": page}}}
        if path.startswith(REPO + "/commits/tags/"):
            tag = path.removeprefix(REPO + "/commits/tags/")
            return (200, {"sha": self.tags[tag]}) if tag in self.tags else (
                422, {"message": f"No commit found for SHA: tags/{tag}"})
        path = path.removeprefix(REPO + "/releases")
        if path.startswith("/tags/"):
            public = [r for r in self.releases.values()
                      if r["tag_name"] == path[6:] and not r["draft"]]
            return (200, self.view(public[0])) if public else (404, {"message": "Not Found"})
        if path == "/latest":
            r = self.releases.get(self.latest)
            return (200, self.view(r)) if r else (404, {"message": "Not Found"})
        if path == "":
            size, page = (int(query.get(k, [d])[0]) for k, d in (("per_page", "30"), ("page", "1")))
            return self.create(json.loads(body)) if method == "POST" else (
                200, [self.view(r) for r in self.listed()[size * (page - 1):size * page]])
        if m := re.fullmatch(r"/assets/(\d+)", path):
            for r in self.releases.values():
                r["assets"] = [a for a in r["assets"] if a["id"] != int(m[1])]
            return 204, None
        number, _, assets = path[1:].partition("/")
        r = self.releases.get(int(number)) if number.isdigit() else None
        if r is None:
            return 404, {"message": "Not Found"}
        if assets:
            return (201, self.attach(r, query["name"][0], body)) if method == "POST" and not any(
                a["name"] == query["name"][0] for a in r["assets"]) else (
                200, r["assets"]) if method == "GET" else (422, self.already_exists())
        if method == "PATCH":
            self.update(r, json.loads(body))
        if method == "DELETE":
            del self.releases[r["id"]]      # the tag stays
            return 204, None
        return 200, self.view(r)

    def already_exists(self):
        return {"message": "Validation Failed", "errors": [{"code": "already_exists"}]}

    def create(self, data):
        r = {"id": self.new_id(), "tag_name": data["tag_name"], "name": data.get("name"),
             "body": data.get("body") or "", "draft": True, "prerelease": bool(data.get("prerelease")),
             "assets": [], "born": time.monotonic()}
        self.releases[r["id"]] = r
        if not data.get("draft"):
            self.update(r, {"draft": False, "make_latest": data.get("make_latest", "true")})
        return 201, self.view(r)

    def attach(self, r, name, body):
        asset = {"id": self.new_id(), "name": name, "label": None, "state": "uploaded",
                 "size": len(body), "digest": "sha256:" + hashlib.sha256(body).hexdigest()}
        r["assets"].append(asset)
        self.stored[asset["id"]] = body
        return asset

    def update(self, r, data):
        r["prerelease"] = data.get("prerelease", r["prerelease"])
        goes_public = data.get("draft") is False and r["draft"]
        if goes_public:
            r["draft"] = False
            self.tags.setdefault(r["tag_name"], NEWEST)     # a missing tag appears now, and not with the draft
            self.published_with.append(len(r["assets"]))
        wish = data.get("make_latest", "true" if goes_public else "false")
        if wish != "false" and not r["draft"] and not r["prerelease"]:
            self.latest = r["id"]

    def public(self, tag="v2.4.1"):
        return [r for r in self.releases.values() if r["tag_name"] == tag and not r["draft"]]

    def state(self):
        rows = [f"{'draft' if r['draft'] else 'public release'} {r['id']} with "
                f"{len(r['assets'])} files" for r in self.releases.values()]
        return f"{', '.join(rows) or 'no release'}; tags: {', '.join(sorted(self.tags)) or 'none'}"


def serve(github):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def answer(self):
            url, body = urlsplit(self.path), self.read_body()
            request = f"{self.command} {url.path.removeprefix(REPO)}"
            if "name=" in url.query:
                request += f"?name={parse_qs(url.query)['name'][0]}"
            if github.slow and github.slow[0] in request:
                time.sleep(github.slow[1])
            with github.lock:
                is_write = self.command not in ("GET", "HEAD") and url.path != "/graphql"
                github.writes += is_write
                trouble = github.trouble(github.writes, request) if is_write else None
            if trouble == "late":
                time.sleep(2)
            with github.lock:
                status, reply = (None, None) if trouble == "request lost" else github.handle(
                    self.command, url.path, parse_qs(url.query), body)
                if is_write and self.command in ("POST", "PATCH") and body[:1] == b"{":
                    request += f"  draft={str(json.loads(body).get('draft')).lower()}"
                github.log.append(f"{request}  ->  {status or 'nothing'}"
                                  + (f"  ({trouble})" if trouble else ""))
            if trouble in ("request lost", "reply lost"):
                self.close_connection = True
                return self.connection.shutdown(socket.SHUT_RDWR)
            if trouble in ("hangs", "late"):
                self.close_connection = True
                self.connection.settimeout(None)
                return self.connection.recv(1)          # until the caller gives up
            if trouble == "bad gateway":
                status, reply = 502, {"message": "Bad Gateway"}
            payload = b"" if reply is None else json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)

        def read_body(self):
            if self.headers.get("Transfer-Encoding", "").lower() != "chunked":
                return self.rfile.read(int(self.headers.get("Content-Length") or 0))
            parts = []
            while size := int(self.rfile.readline().split(b";")[0], 16):
                parts.append(self.rfile.read(size))
                self.rfile.readline()
            self.rfile.readline()
            return b"".join(parts)

        do_GET = do_HEAD = do_POST = do_PATCH = do_DELETE = answer

        def log_message(self, *args):
            pass

    class Server(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):
            pass                            # a client that hung up is part of the experiment

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
