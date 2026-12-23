"""Write down the settings that guard a release, as they are today.

    python settings.py larkspur/larkspur > settings.json

Git keeps every version of a workflow file. The settings around it can change tomorrow, and nobody can say afterward
what they were on the day of a release. This asks GitHub for every environment with its reviewers and the branches it
accepts, and for every ruleset, and prints the answers with the date. File it with the evidence of the release, and
compare it with the last one:   git diff --no-index settings-2.4.0.json settings-2.4.1.json

Needs gh, GitHub's own command, signed in. In a workflow, the job needs the permission `actions: read`, and the step
`GH_TOKEN: ${{ github.token }}` in its `env`.

Two things have to be written down by hand. Who may bypass a ruleset is shown only to people who may change that ruleset.
And GitHub's reference names no field that says whether administrators may skip the rules of an environment.
What can't be read is written down as "unknown", and the exit code is then 1.
"""
import datetime, json, re, subprocess, sys
from urllib.parse import quote

NOISE = re.compile(r"(^|_)(url|links)$|^(node|gravatar)_id$")          # addresses and the like, no settings


def ask(path):
    """GitHub's answer without the noise, or why there is none. A gap must not look like an empty answer."""
    done = subprocess.run(["gh", "api", path], capture_output=True, encoding="utf-8")
    if done.returncode:
        return "unknown: " + (done.stderr.strip().splitlines() or ["gh gave no reason"])[0]
    return json.loads(done.stdout, object_hook=lambda d: {k: v for k, v in d.items() if not NOISE.search(k)})


def accepts(repo, name, policy):
    """Which branches and tags may use this environment?"""
    if not policy:
        return "every branch and tag"
    if policy["protected_branches"]:
        return "protected branches"
    found = ask(f"repos/{repo}/environments/{quote(name, safe='')}/deployment-branch-policies?per_page=100")
    return found if isinstance(found, str) else [p["name"] for p in found["branch_policies"]]


def ruleset(repo, number):
    answer = ask(f"repos/{repo}/rulesets/{number}")
    if isinstance(answer, dict):
        answer.setdefault("bypass_actors", "not shown to this login")
    return answer


def settings(repo):
    environments = ask(f"repos/{repo}/environments?per_page=100")
    if isinstance(environments, dict):
        environments = {e["name"]: {"accepts": accepts(repo, e["name"], e.get("deployment_branch_policy")),
                                    "rules": [r for r in e.get("protection_rules", []) if r["type"] != "branch_policy"]}
                        for e in environments["environments"]}
    rulesets = ask(f"repos/{repo}/rulesets?per_page=100")               # those of the organization included
    if isinstance(rulesets, list):
        rulesets = {r["name"]: ruleset(repo, r["id"]) for r in rulesets}
    asked = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"repository": repo, "asked": asked, "environments": environments, "rulesets": rulesets}


if __name__ == "__main__":
    text = json.dumps(settings(sys.argv[1]), indent=1)
    print(text)
    gaps = text.count('"unknown: ')
    if gaps:
        sys.exit(f"{gaps} of the answers are missing")
