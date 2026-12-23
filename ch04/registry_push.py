"""Push and pull a file with a container registry, using nothing but HTTP.
Start one first:  registry serve registry.yml   (github.com/distribution/distribution)"""
import hashlib, http.client, json, sys
from urllib.parse import urlsplit

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:46217"
SHOW = ("Location", "Docker-Content-Digest", "Content-Type", "Cache-Control", "Etag", "Allow", "OCI-Subject")


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def ask(method, path, body=b"", quiet=False, **headers):
    c = http.client.HTTPConnection(HOST, timeout=20)
    c.request(method, path, body, {k.replace("_", "-"): v for k, v in headers.items()})
    r = c.getresponse()
    data = r.read()
    if not quiet:
        print(f"{method} {path}" + (f"   ({len(body)} bytes)" if body else ""))
        print(f"  {r.status} {r.reason}")
        for h in SHOW:
            if r.getheader(h):
                print(f"  {h}: {r.getheader(h)}")
        if r.status >= 400:
            print(" ", data.decode().strip()[:300])
    return r, data


def push_blob(data, claimed=None):
    r, _ = ask("POST", "/v2/larkspur/blobs/uploads/")
    where = urlsplit(r.getheader("Location"))
    join = "&" if where.query else "?"
    path = where.path + (f"?{where.query}" if where.query else "")
    return ask("PUT", f"{path}{join}digest={claimed or digest(data)}", data,
               Content_Type="application/octet-stream")


def manifest_for(setup, artifact_type, **extra):
    empty = b"{}"
    return json.dumps({
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "artifactType": artifact_type,
        "config": {"mediaType": "application/vnd.oci.empty.v1+json", "digest": digest(empty), "size": 2},
        "layers": [{"mediaType": "application/octet-stream", "digest": digest(setup), "size": len(setup),
                    "annotations": {"org.opencontainers.image.title": extra.pop("title")}}],
        **extra}, indent=2).encode()


MANIFEST = "application/vnd.oci.image.manifest.v1+json"

if __name__ == "__main__":
    setup = b"installer bytes"
    print("== is it a registry?"); ask("GET", "/v2/")
    print("== push the installer"); push_blob(setup)
    print("== push the empty config"); push_blob(b"{}")
    print("== push the manifest under a tag")
    m = manifest_for(setup, "application/vnd.larkspur.installer", title="setup.exe")
    print(m.decode())
    ask("PUT", "/v2/larkspur/manifests/2.4.1", m, Content_Type=MANIFEST)
    print("== the same manifest under a second tag")
    ask("PUT", "/v2/larkspur/manifests/stable", m, Content_Type=MANIFEST)
    print("== is the blob already there?"); ask("HEAD", f"/v2/larkspur/blobs/{digest(setup)}")
    print("== pull by tag"); r, got = ask("GET", "/v2/larkspur/manifests/stable", Accept=MANIFEST)
    layer = json.loads(got)["layers"][0]["digest"]
    print("  manifest hash matches the header:", digest(got) == r.getheader("Docker-Content-Digest"))
    r, data = ask("GET", f"/v2/larkspur/blobs/{layer}")
    print("  body:", data, "hash matches the name we asked for:", digest(data) == layer)
    print("== other bytes under the installer's digest"); push_blob(b"other bytes", claimed=digest(setup))
    print("== tags"); print(" ", ask("GET", "/v2/larkspur/tags/list", quiet=True)[1].decode().strip())
