"""Run after registry_push.py: move a tag, attach a parts list, try to delete."""
import json, sys
from registry_push import MANIFEST, ask, digest, manifest_for, push_blob

setup, fixed = b"installer bytes", b"installer bytes, fixed"
old = manifest_for(setup, "application/vnd.larkspur.installer", title="setup.exe")
new = manifest_for(fixed, "application/vnd.larkspur.installer", title="setup.exe")
short = lambda text: text[:19]


def tag(name):
    r, _ = ask("HEAD", f"/v2/larkspur/manifests/{name}", quiet=True, Accept=MANIFEST)
    return short(r.getheader("Docker-Content-Digest") or str(r.status))


print("== move the tag: push a different manifest under 'stable'")
print("  2.4.1", tag("2.4.1"), " stable", tag("stable"))
push = [ask("POST", "/v2/larkspur/blobs/uploads/", quiet=True)]
r = push[0][0]
where = r.getheader("Location").split("/", 3)[3]
print("  blob", ask("PUT", f"/{where}&digest={digest(fixed)}", fixed, quiet=True,
                    Content_Type="application/octet-stream")[0].status)
print("  put stable", ask("PUT", "/v2/larkspur/manifests/stable", new, quiet=True, Content_Type=MANIFEST)[0].status)
print("  2.4.1", tag("2.4.1"), " stable", tag("stable"))
print("  the old one, by digest:", ask("GET", f"/v2/larkspur/manifests/{digest(old)}", quiet=True, Accept=MANIFEST)[0].status)
print("  can we ask for create-only? put stable, If-None-Match: *  ->",
      ask("PUT", "/v2/larkspur/manifests/stable", old, quiet=True, Content_Type=MANIFEST, If_None_Match="*")[0].status,
      " stable is now", tag("stable"))
ask("PUT", "/v2/larkspur/manifests/stable", new, quiet=True, Content_Type=MANIFEST)

print("== attach a parts list to 2.4.1")
parts = b'{"bomFormat": "CycloneDX"}'
r, _ = ask("POST", "/v2/larkspur/blobs/uploads/", quiet=True)
where = r.getheader("Location").split("/", 3)[3]
ask("PUT", f"/{where}&digest={digest(parts)}", parts, quiet=True, Content_Type="application/octet-stream")
sbom = manifest_for(parts, "application/vnd.cyclonedx+json", title="sbom.cdx.json",
                    subject={"mediaType": MANIFEST, "digest": digest(old), "size": len(old)})
print(json.dumps(json.loads(sbom)["subject"]))
r, _ = ask("PUT", f"/v2/larkspur/manifests/{digest(sbom)}", sbom, Content_Type=MANIFEST)
print("  2.4.1 is still", tag("2.4.1"))
ask("GET", f"/v2/larkspur/referrers/{digest(old)}")

print("== delete the installer")
ask("DELETE", f"/v2/larkspur/manifests/{digest(old)}")
