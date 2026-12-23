"""Signed Git tags: what is signed, and what verify-tag does not compare. Needs git and gpg.

Runs with its own empty Git configuration and a throwaway key, so it can't touch yours.
"""
import os, subprocess, tempfile
from pathlib import Path

home = Path(tempfile.mkdtemp())
env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GNUPGHOME": "../keys"}
# (The keys are named as seen from repo, because the gpg that comes with Git for Windows can't read C:\\...)
(home / "keys").mkdir(mode=0o700)
(home / "repo").mkdir()


def run(*args, check=True):
    done = subprocess.run(args, cwd=home / "repo", env=env, check=check, capture_output=True, text=True)
    return done.returncode, (done.stdout + done.stderr).strip()


who = "Larkspur releases <release@example.com>"
run("gpg", "--batch", "--passphrase", "", "--quick-gen-key", who, "ed25519", "sign", "0")
fingerprint = next(line.split(":")[9] for line in run("gpg", "--list-keys", "--with-colons")[1].splitlines()
                   if line.startswith("fpr"))
run("git", "init", "-q")
for key, value in {"user.name": "demo", "user.email": "release@example.com", "gpg.format": "openpgp",
                   "user.signingkey": fingerprint}.items():
    run("git", "config", key, value)
for version, message in (("v2.3.0", "Say hello"), ("v2.4.1", "Fix greeting")):
    run("git", "commit", "-q", "--allow-empty", "-m", message)
    run("git", "tag", "-s", "-m", f"Larkspur {version[1:]}", version)

print(run("git", "cat-file", "tag", "v2.4.1")[1].split("\n-----")[0])
print("as made:               exit", run("git", "verify-tag", "v2.4.1", check=False)[0])
run("git", "update-ref", "refs/tags/v2.4.1", run("git", "rev-parse", "v2.3.0")[1])
print("v2.3.0's tag as v2.4.1: exit", run("git", "verify-tag", "v2.4.1", check=False)[0])
print("asked for, signed as:  ", run("git", "for-each-ref", "--format=%(refname:short) %(tag)", "refs/tags/v2.4.1")[1])
run("git", "tag", "-f", "v2.4.1", "HEAD")
print("moved without a key:   exit", run("git", "verify-tag", "v2.4.1", check=False)[0])
subprocess.run(["gpgconf", "--kill", "all"], cwd=home / "repo", env=env)
