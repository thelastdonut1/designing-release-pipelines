"""What settings.py writes down about a repository with the settings of the book in it.

    python try_settings.py

GitHub's part is played by a table of made-up answers. Their form is the one that GitHub's REST reference prints for
these addresses, with one field more, `can_admins_bypass`, which GitHub really sends. An address that isn't in the table
is refused, as it is for a login without the right.
"""
import json, subprocess, sys
import settings

REPO, API = "larkspur/larkspur", "https://api.github.com/repos/larkspur/larkspur"
TEAM = {"id": 1, "node_id": "MDQ6VGVhbTE=", "url": "https://api.github.com/teams/1", "name": "Release", "slug": "release"}
BRANCHES = {"id": 3756, "node_id": "MDQ6R2F0ZTM3NTY=", "type": "branch_policy"}


def environment(number, name, rules, branches):
    policy = {"protected_branches": False, "custom_branch_policies": True} if branches else None
    return {"id": number, "node_id": "MDEx", "name": name, "url": f"{API}/environments/{name}",
            "created_at": "2026-11-23T22:00:40Z", "updated_at": "2026-12-01T09:12:00Z",
            "protection_rules": rules + [BRANCHES] * bool(branches), "deployment_branch_policy": policy,
            "can_admins_bypass": not branches}


def ruleset(number, name, target, include, rules):
    return {"id": number, "name": name, "target": target, "source_type": "Repository", "source": REPO, "enforcement": "active",
            "conditions": {"ref_name": {"include": include, "exclude": []}}, "rules": rules, "node_id": "RRS_lACk",
            "_links": {"self": {"href": f"{API}/rulesets/{number}"}}, "created_at": "2026-11-23T22:00:40Z",
            "updated_at": "2026-12-01T09:12:00Z"}


REVIEWER = {"id": 3755, "node_id": "MDQ6R2F0ZTM3NTU=", "type": "required_reviewers", "prevent_self_review": True,
            "reviewers": [{"type": "Team", "reviewer": TEAM}]}
REVIEW = {"required_approving_review_count": 1, "require_code_owner_review": True, "dismiss_stale_reviews_on_push": True,
          "require_last_push_approval": True, "required_review_thread_resolution": False}
RULESETS = [
    ruleset(42, "reviewed branches", "branch", ["refs/heads/main", "refs/heads/release/*"],
            [{"type": "deletion"}, {"type": "non_fast_forward"}, {"type": "pull_request", "parameters": REVIEW}]),
    ruleset(43, "new release branches", "branch", ["refs/heads/release/*"], [{"type": "creation"}]),
    ruleset(44, "release tags", "tag", ["refs/tags/v*"], [{"type": "deletion"}, {"type": "update"}])]
POLICIES = {"total_count": 2, "branch_policies": [{"id": 361471, "node_id": "MDE2", "name": "release/*"},
                                                  {"id": 361472, "node_id": "MDE2", "name": "main"}]}
ANSWERS = {
    "environments?per_page=100": {"total_count": 4, "environments": [
        environment(1, "release-gate", [REVIEWER], True), environment(2, "signing", [], True),
        environment(3, "release", [], True), environment(4, "typo-in-a-workflow", [], False)]},
    "rulesets?per_page=100": RULESETS,
    "branches?protected=true&per_page=100": [{"name": n, "protected": True} for n in ("main", "release/2.2")],
} | {f"environments/{name}/deployment-branch-policies?per_page=100": POLICIES for name in ("release-gate", "signing")} \
  | {f"rulesets/{r['id']}": r for r in RULESETS}


def github(command, **options):
    path = command[-1].removeprefix(f"repos/{REPO}/")
    if path in ANSWERS:
        return subprocess.CompletedProcess(command, 0, json.dumps(ANSWERS[path]), "")
    return subprocess.CompletedProcess(command, 1, "", "gh: Resource not accessible by integration (HTTP 403)\n")


settings.subprocess.run = github
found = settings.settings(REPO)
print(json.dumps(found, indent=1))
print("\nunknown:", json.dumps(found).count('"unknown: '), "(the branches of `release` were refused on purpose)", file=sys.stderr)
