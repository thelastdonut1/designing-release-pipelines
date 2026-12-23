"""Fetch what npm_line.py, npm_record.py, npm_record_tampered.py and who_signed.py read, into the folder data.

These are the files that the first lines of those programs name. Needs the network and the sigstore package.
"""
import importlib.util, shutil, urllib.request
from pathlib import Path

NPM = "https://registry.npmjs.org"
FILES = {
    "packument.json": "sigstore",
    "keys.json": "-/npm/v1/keys",
    "sigstore-3.0.0.tgz": "sigstore/-/sigstore-3.0.0.tgz",
    "att-3.0.0.json": "-/npm/v1/attestations/sigstore@3.0.0",
    "att-5.0.3.json": "-/npm/v1/attestations/sigstore@5.0.3",
    "att-semver-7.8.6.json": "-/npm/v1/attestations/semver@7.8.6",
}

if __name__ == "__main__":
    data = Path("data")
    data.mkdir(exist_ok=True)
    for name, address in FILES.items():
        with urllib.request.urlopen(f"{NPM}/{address}", timeout=60) as reply:
            (data / name).write_bytes(reply.read())
    package = Path(importlib.util.find_spec("sigstore").origin).parent
    shutil.copy(next(package.glob("_store/*tuf-repo-cdn.sigstore.dev/trusted_root.json")), data)
    print(len(list(data.iterdir())), "files in", data)
