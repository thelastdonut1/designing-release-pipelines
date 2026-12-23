"""Ask gh about a file that was built on a branch nobody had merged, adding one condition at a time.

    python which_branch.py        (needs GitHub CLI on the PATH, but no network and no login)

data/unmerged holds a made-up file and the record that GitHub's action made for it on December 23, 2026. The workflow
that made both exists only on the branch try/attest. The third file holds the public keys of Sigstore, which signed the
record. The last question is the control: asked for the branch that the file really came from, gh accepts it.
"""
import subprocess
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "unmerged"
REPO = "thelastdonut1/designing-release-pipelines"
CHECK = ["gh", "attestation", "verify", DATA / "made-up.txt", "--bundle", DATA / "record.jsonl",
         "--custom-trusted-root", DATA / "trusted_root.jsonl"]


def ask(*conditions: str) -> str:
    done = subprocess.run([*CHECK, *conditions], capture_output=True, text=True)
    if done.returncode == 0:
        return "accepted"
    why = next((line for line in done.stderr.splitlines() if line.startswith("Error: ")), "Error: no reason given")
    return "refused: " + why.removeprefix("Error: ").split(", ")[-1]


repository = ["--repo", REPO]
workflow = ["--signer-workflow", f"{REPO}/.github/workflows/try-attest.yml"]
machine = ["--deny-self-hosted-runners"]
print("the right repository             ", ask(*repository))
print("+ the right workflow             ", ask(*repository, *workflow))
print("+ only GitHub's own machines     ", ask(*repository, *workflow, *machine))
print("+ the branch main                ", ask(*repository, *workflow, *machine, "--source-ref", "refs/heads/main"))
print("\nthe branch it really came from   ", ask(*repository, *workflow, *machine, "--source-ref", "refs/heads/try/attest"))
