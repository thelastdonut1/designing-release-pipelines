"""What deleting means in a registry. Needs 'delete: {enabled: true}' under storage in registry.yml."""
from registry_push import MANIFEST, ask, digest, manifest_for

setup = b"installer bytes"
manifest = manifest_for(setup, "application/vnd.larkspur.installer", title="setup.exe")


def status(method, path):
    return ask(method, path, quiet=True, Accept=MANIFEST)[0].status


print("delete tag stable      ", status("DELETE", "/v2/larkspur/manifests/stable"))
print("get 2.4.1              ", status("GET", "/v2/larkspur/manifests/2.4.1"))
print("delete manifest        ", status("DELETE", f"/v2/larkspur/manifests/{digest(manifest)}"))
print("get 2.4.1              ", status("GET", "/v2/larkspur/manifests/2.4.1"))
print("get installer by digest", status("GET", f"/v2/larkspur/blobs/{digest(setup)}"))
