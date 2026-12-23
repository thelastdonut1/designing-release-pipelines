"""Look a tag up once. Run after registry_push.py; somebody moves the tag between two jobs."""
from registry_push import MANIFEST, ask, digest, manifest_for, push_blob

setup, other = b"installer bytes", b"installer bytes, rebuilt in between"


def resolve(tag):
    _, manifest = ask("GET", f"/v2/larkspur/manifests/{tag}", quiet=True, Accept=MANIFEST)
    return digest(manifest)


def push(data, tag):
    push_blob_quietly(data)
    m = manifest_for(data, "application/vnd.larkspur.installer", title="setup.exe")
    ask("PUT", f"/v2/larkspur/manifests/{tag}", m, quiet=True, Content_Type=MANIFEST)


def push_blob_quietly(data):
    r, _ = ask("POST", "/v2/larkspur/blobs/uploads/", quiet=True)
    where = r.getheader("Location").split("/", 3)[3]
    ask("PUT", f"/{where}&digest={digest(data)}", data, quiet=True, Content_Type="application/octet-stream")


push(setup, "stable")
scanned = resolve("stable")
print("job 1 scans stable         ", scanned[:19] + "...")
push(other, "stable")
print("(another push moves the tag)")
print("job 2 signs stable         ", resolve("stable")[:19] + "...")
print("job 2 signs what job 1 saw ", resolve(scanned)[:19] + "...")
r, _ = ask("GET", "/v2/larkspur/manifests/stable", quiet=True, Accept=MANIFEST)
print("the header says the same   ", r.getheader("Docker-Content-Digest") == resolve("stable"))
push(setup, "stable")
