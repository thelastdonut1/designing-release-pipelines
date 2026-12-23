"""Fetch what npm_line.py, npm_record.py, npm_record_tampered.py, who_signed.py and which_branch.py read, into the folder data.

These are the files that the first lines of those programs name. Needs the network and the sigstore package.
"""
import importlib.util, json, shutil, urllib.request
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
    keys = next(package.glob("_store/*tuf-repo-cdn.sigstore.dev/trusted_root.json"))
    shutil.copy(keys, data)
    # gh wants the same keys as one line of text
    (data / "unmerged" / "trusted_root.jsonl").write_text(json.dumps(json.loads(keys.read_text(encoding="utf-8"))) + "\n")
    print(", ".join(sorted(p.name for p in data.iterdir() if p.is_file())))
