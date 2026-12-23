"""Check a record whose signing certificate expired long ago, without a network.

    python old_certificate.py trusted_root.jsonl

Fetches sigstore 3.0.0 and its provenance from npm (the record Chapter 1 decoded), then needs openssl and gh on the PATH.
Make the trusted root file once, on a connected machine: gh attestation trusted-root > trusted_root.jsonl
"""
import base64, json, os, subprocess, sys, tempfile, urllib.request
from datetime import datetime, timezone
from pathlib import Path

NPM = "https://registry.npmjs.org"


def get(url: str) -> bytes:
    return urllib.request.urlopen(url, timeout=30).read()


def pem(der_base64: str) -> str:
    return "-----BEGIN CERTIFICATE-----\n" + der_base64 + "\n-----END CERTIFICATE-----\n"


def tool(*args, **kw) -> tuple:
    done = subprocess.run(args, capture_output=True, text=True, **kw)
    return done.returncode, done.stdout + done.stderr


roots = Path(sys.argv[1]).resolve()
work = Path(tempfile.mkdtemp())
(work / "sigstore.tgz").write_bytes(get(f"{NPM}/sigstore/-/sigstore-3.0.0.tgz"))
records = json.loads(get(f"{NPM}/-/npm/v1/attestations/sigstore@3.0.0"))["attestations"]
bundle = next(r["bundle"] for r in records if r["predicateType"].startswith("https://slsa.dev/"))
(work / "bundle.json").write_text(json.dumps(bundle))

proof = bundle["verificationMaterial"]
(work / "leaf.pem").write_text(pem(proof["x509CertificateChain"]["certificates"][0]["rawBytes"]))
authorities = json.loads(roots.read_text().splitlines()[0])["certificateAuthorities"]
(work / "chain.pem").write_text("".join(pem(c["rawBytes"]) for a in authorities for c in a["certChain"]["certificates"]))
stamped = int(proof["tlogEntries"][0]["integratedTime"])

_, dates = tool("openssl", "x509", "-in", str(work / "leaf.pem"), "-noout", "-dates")
print("certificate      ", " ".join(d.split("=")[1] for d in dates.split("\n") if d))
print("log entry stamped", datetime.fromtimestamp(stamped, timezone.utc).strftime("%b %d %H:%M:%S %Y"), "GMT")
print("checked on       ", datetime.now(timezone.utc).strftime("%b %d %H:%M:%S %Y"), "GMT\n")

ask = ("openssl", "verify", "-CAfile", str(work / "chain.pem"), "-purpose", "any")
for when, extra in (("valid today?", ()), ("valid when the log saw it?", ("-attime", str(stamped)))):
    code, said = tool(*ask, *extra, str(work / "leaf.pem"))
    print(f"{when:28}{'yes' if code == 0 else next(l for l in said.splitlines() if 'error' in l).split(': ')[-1]}")

no_network = {**os.environ, "HTTPS_PROXY": "http://127.0.0.1:1", "HTTP_PROXY": "http://127.0.0.1:1", "NO_PROXY": "",
              "GH_TOKEN": "", "GITHUB_TOKEN": "", "GH_CONFIG_DIR": str(work / "none")}
stripped = json.loads(json.dumps(bundle))
stripped["verificationMaterial"]["tlogEntries"] = []
(work / "stripped.json").write_text(json.dumps(stripped))
for what, file in (("gh, network cut off", "bundle.json"), ("gh, log entry removed", "stripped.json")):
    code, _ = tool("gh", "attestation", "verify", str(work / "sigstore.tgz"), "--bundle", str(work / file), "--digest-alg", "sha512",
                   "--custom-trusted-root", str(roots), "-R", "sigstore/sigstore-js",
                   "--signer-workflow", "sigstore/sigstore-js/.github/workflows/release.yml", "--source-ref", "refs/heads/main",
                   env=no_network)
    print(f"{what:28}{'verified' if code == 0 else 'refused'}")
