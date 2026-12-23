"""Runs the shell steps of .github/workflows/release.yml here, against a stand-in for GitHub.

    python tests/rehearse_workflow.py           needs Linux, bash, jq and PyYAML

This shows that the commands in the workflow fit together: the files, the quoting, the order,
and what happens when something is wrong. It can't show how GitHub's own parts behave. The
`uses:` steps, the permissions, the environments and the concurrency are imitated or skipped.
`gh` is a small script that keeps a "repository" in a JSON file, and `curl` another one that
sees only what a stranger may see there. It ends with an error if a release got further than it
should have, or not as far.
"""
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from practice import ROOT, new_practice

FAKE_GH = '''#!/usr/bin/env python3
import hashlib, json, os, pathlib, re, shutil, subprocess, sys
state = pathlib.Path(os.environ["FAKE_GITHUB"]); hub = json.loads(state.read_text())
words = sys.argv[1:]
option = lambda name, default=None: words[words.index(name) + 1] if name in words else default
def show(value):
    if option("--jq"):
        value = subprocess.run(["jq", "-r", option("--jq")], input=json.dumps(value), text=True,
                               capture_output=True, check=True).stdout
    else:
        value = json.dumps(value)
    sys.stdout.write(value)
def find(tag):
    if tag.startswith("--"): tag = hub["latest"]
    found = [r for r in hub["releases"] if r["tag_name"] == tag]
    return found[0] if found else sys.exit("release not found")
def digest(path): return "sha256:" + hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
folder = state.parent / "assets"
if words[0] == "api":
    path = next(w for w in words if w.startswith("repos/")).split("/", 3)[3]
    if "DELETE" in words:
        hub["releases"] = [r for r in hub["releases"] if str(r["id"]) != path.split("/")[1]]
    elif path == "releases":
        sees_drafts = os.environ["JOB"] not in ("check", "build", "assemble")
        show([r for r in hub["releases"] if sees_drafts or not r["draft"]])
    elif path.startswith("environments/"):
        name = path.split("/")[1]
        if name not in hub["environments"]:
            show({"message": "Not Found"}); sys.exit("gh: Not Found (HTTP 404)")
        show({"protection_rules": [{"type": rule} for rule in hub["environments"][name]]})
    elif path.startswith("commits/tags/"): show({"sha": hub["tags"][path.split("/")[2]]})
    elif path == f"actions/runs/{os.environ['GITHUB_RUN_ID']}/approvals":
        show([{"state": "approved", "comment": "", "user": {"login": "octocat"},
               "environments": [{"name": "beta"}]}])
    else: sys.exit(f"stand-in: unknown path {path}")
elif words[:2] == ["release", "create"]:
    notes = option("--notes-file")
    files = [w for w in words[3:] if pathlib.Path(w).is_file() and w != notes]
    hub["next"] += 1; (folder / str(hub["next"])).mkdir(parents=True)
    for f in files: shutil.copy(f, folder / str(hub["next"]))
    hub["releases"].append({"id": hub["next"], "tag_name": words[2], "draft": "--draft" in words,
                            "prerelease": "--prerelease" in words,
                            "body": pathlib.Path(notes).read_text(),
                            "author": {"login": "github-actions[bot]"}})
elif words[:2] == ["release", "upload"]:
    if not find(words[2])["draft"]: sys.exit("HTTP 422: the release is immutable")
    shutil.copy(words[3], folder / str(find(words[2])["id"]))
elif words[:2] == ["release", "download"]:
    shutil.copytree(folder / str(find(words[2])["id"]), option("--dir"))
elif words[:2] == ["release", "view"]:
    release = find(words[2]); here = folder / str(release["id"])
    show({"isDraft": release["draft"], "tagName": release["tag_name"], "assets": [
        {"name": f.name, "digest": digest(f)} for f in (sorted(here.iterdir()) if here.exists() else [])]})
elif words[:2] == ["release", "list"]:
    show([{"tagName": r["tag_name"]} for r in hub["releases"] if not r["draft"] and not r["prerelease"]])
elif words[:2] == ["release", "edit"]:
    release = find(words[2])
    if "--draft=false" in words: release["draft"] = False; hub["not found yet"] = hub["lag"]
    if "--prerelease" in words: release["prerelease"] = True
    if "--prerelease=false" in words: release["prerelease"] = False
    if "--latest=true" in words: hub["latest"] = words[2]
elif words[:2] == ["attestation", "verify"]:
    if digest(words[2]) not in hub["attested"]: sys.exit("no attestations found")
    if option("--source-ref") != os.environ["GITHUB_REF"]: sys.exit("wrong tag")
    if option("--source-digest", os.environ["GITHUB_SHA"]) != os.environ["GITHUB_SHA"]:
        sys.exit("wrong commit")
else: sys.exit(f"stand-in: unknown command {words}")
state.write_text(json.dumps(hub))
'''
FAKE_CURL = '''#!/usr/bin/env python3
import json, os, pathlib, shutil, sys
state = pathlib.Path(os.environ["FAKE_GITHUB"]); hub = json.loads(state.read_text())
tag, name = sys.argv[-1].split("/")[-2:]
tries = 1 + int(sys.argv[sys.argv.index("--retry") + 1])
while tries and hub["not found yet"]: tries -= 1; hub["not found yet"] -= 1
state.write_text(json.dumps(hub))
found = [r for r in hub["releases"] if r["tag_name"] == tag and not r["draft"]]
file = state.parent / "assets" / str(found[0]["id"]) / name if found else None
if not tries or not file or not file.exists():
    sys.exit("curl: (22) The requested URL returned error: 404")
shutil.copy(file, name)
'''
FAKE_PYTHON = f'''#!/bin/sh
exec {sys.executable} -c "
import runpy, sys
from pipeline import common
common.platform_name = lambda: '$PLATFORM'
sys.argv[:1] = []
runpy.run_module('pipeline', run_name='__main__', alter_sys=True)" "${{@:2}}"
'''.replace("#!/bin/sh", "#!/bin/bash")


class GitHub:
    def __init__(self, folder: Path, project: Path, tag: str):
        self.folder, self.project, self.tag = folder, project, tag
        git = ["git", "-C", str(project), "rev-parse", "HEAD"]
        self.sha = subprocess.run(git, capture_output=True, text=True, check=True).stdout.strip()
        self.state = folder / "hub.json"
        self.state.write_text(json.dumps({
            "releases": [], "next": 0, "attested": [], "latest": None, "tags": {tag: self.sha},
            "lag": 2, "not found yet": 0,       # how often strangers get a 404 after publishing
            "environments": {"beta": ["required_reviewers"], "stable": ["required_reviewers"]}}))
        (folder / "bin").mkdir()
        for name, text in (("gh", FAKE_GH), ("curl", FAKE_CURL), ("python", FAKE_PYTHON)):
            (folder / "bin" / name).write_text(text)
            (folder / "bin" / name).chmod(0o755)

    def change(self, edit) -> None:
        hub = json.loads(self.state.read_text())
        edit(hub)
        self.state.write_text(json.dumps(hub))

    def run(self, name: str, job: dict, matrix: dict, results: dict) -> str:
        """Run one job in an empty folder. Returns "" or the output of the step that failed."""
        here = Path(tempfile.mkdtemp(dir=self.folder))
        output, summary = here.with_suffix(".output"), self.folder / f"summary-{name}.md"
        output.touch()
        values = {"github.ref_name": self.tag, "github.token": "x", "github.repository": "o/larkspur",
                  "matrix.platform": matrix.get("platform", ""), "steps.sign.outputs.bundle-path": "bundle",
                  "!github.event.repository.private": "yes",
                  "github.event.repository.private && vars.ENTERPRISE_CLOUD != 'true'": "",
                  "needs.publish.outputs.files": results.get("files", ""),
                  "needs.publish.result": results.get("publish", "skipped")}

        def fill(text) -> str:
            return re.sub(r"\$\{\{ (.*?) \}\}", lambda m: str(values[m[1]]), str(text))
        for step in job["steps"]:
            values["steps.out.outputs.draft == 'true'"] = output.read_text()[:10] == "draft=true" or ""
            if not fill(step.get("if", "yes")):
                continue
            uses, given = step.get("uses", "").split("@")[0], step.get("with", {})
            shelf = self.folder / "artifacts"
            if uses == "actions/checkout":                      # it empties the folder first
                shutil.rmtree(here)
                here.mkdir()
                subprocess.run(["git", "clone", "-q", "--branch", self.tag, "-c", "advice.detachedHead=false",
                                str(self.project), str(here / "x")], check=True)
                shutil.copytree(here / "x", here, dirs_exist_ok=True)
                shutil.rmtree(here / "x")
                shutil.copytree(self.project / "work" / "wheels", here / "work" / "wheels")
            elif uses == "actions/upload-artifact":
                shutil.rmtree(shelf / fill(given["name"]), ignore_errors=True)
                shutil.copytree(here / fill(given["path"]), shelf / fill(given["name"]))
            elif uses == "actions/download-artifact":
                for source in shelf.iterdir():
                    if fnmatch.fnmatch(source.name, given.get("name") or given["pattern"]):
                        shutil.copytree(source, here / given["path"], dirs_exist_ok=True)
            elif uses == "actions/attest":
                found = ["sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in here.glob(given["subject-path"])]
                self.change(lambda hub: hub["attested"].extend(found))
                (here / "bundle").write_text("{}")
            elif "run" in step:
                environment = {**os.environ, "GITHUB_SHA": self.sha, "GITHUB_RUN_ID": "1234567",
                               "GITHUB_REF": f"refs/tags/{self.tag}", "JOB": name,
                               "FAKE_GITHUB": str(self.state), "TAG": self.tag, "GH_REPO": "o/larkspur",
                               "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
                               "PATH": f"{self.folder / 'bin'}:{os.environ['PATH']}"}
                for more in (job.get("env", {}), step.get("env", {})):
                    environment |= {key: fill(value) for key, value in more.items()}
                command = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]]
                done = subprocess.run(command, cwd=here, env=environment, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if done.returncode:
                    short = re.sub("([0-9a-f]{12})[0-9a-f]{20,}", r"\1...", done.stdout.strip())
                    said = short.replace("\n", "\n        ")
                    return f"{name} stops at '{step['name']}'\n        {said}"
        if "outputs" in job:                                    # one, called files
            results["files"] = re.search("<<END\n(.*)\nEND", output.read_text(), re.S)[1]
        return ""

    def release(self, before=lambda job, hub: None) -> str:
        """Run all jobs in order, until one fails. Then only the job that says what to do.

        Once a release is out, an answer can get lost and a job be started again. So the last
        three run twice each, and the second time has to end as well as the first."""
        jobs = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())["jobs"]
        last, results = jobs.pop("stopped"), {}
        for name, job in jobs.items():
            self.change(lambda hub: before(name, hub))
            again = [{}] * 2 if name in ("publish", "look", "promote") else [{}]
            for matrix in job.get("strategy", {}).get("matrix", {}).get("include", again):
                failure = self.run(name, job, matrix, results)
                results[name] = "failure" if failure else "success"
                if failure:
                    self.run("stopped", last, {}, results)
                    advice = (self.folder / "summary-stopped.md").read_text().strip()
                    return f"{failure}\n    " + advice.replace("\n", "\n    ")
        return "everything passed"


class Later:                                        # new_practice expects a test to tidy up for
    todo = []
    addCleanup = todo.append


def unguarded(job, hub):
    hub["environments"]["stable"] = []


def another_workflow_s_draft(job, hub):
    leftovers(job, hub)
    if job == "draft":
        hub["releases"][-1]["body"] = "## What's new, edited by hand"


def spy_in_the_evidence(job, hub):
    """A library that we built with leaves a program where the job that signs might start it."""
    if job == "assemble":
        spy = Path(folder, "artifacts", "built-linux-x64", "evidence", "struct.py")
        spy.write_text("raise SystemExit('code from a build runs in the job that signs')")


def file_added(job, hub):
    if job == "publish":
        Path(folder, "assets", str(hub["next"]), "setup-approval.json").write_bytes(b"evil")


def no_longer_a_pre_release(job, hub):
    """Somebody has edited the draft, and nobody gets as far as the approval for stable."""
    hub["lag"] = 999
    if job == "publish":
        hub["releases"][-1]["prerelease"] = False


def draft_changed(job, hub):
    if job == "publish":
        asset = next(Path(folder, "assets", str(hub["next"])).glob("*win-x64.zip"))
        asset.write_bytes(b"evil")


def tag_moved(job, hub):
    if job == "publish":
        hub["tags"]["v2.4.1"] = "0" * 40


def leftovers(job, hub):
    if job == "draft":
        hub["releases"].append({"id": 99, "tag_name": "v2.4.1", "draft": True, "prerelease": True,
                                "body": "To check a file, ...", "author": {"login": "github-actions[bot]"}})


def somebody_s_draft(job, hub):
    leftovers(job, hub)
    if job == "draft":
        hub["releases"][-1]["author"]["login"] = "octocat"


def never_found(job, hub):
    hub["lag"] = 999


def changed_outside(job, hub):
    if job == "look":
        draft_changed("publish", hub)


def newer_is_out(job, hub):
    if hub["latest"] is None:
        hub["latest"] = "v2.10.0"
        hub["releases"].append({"id": 98, "tag_name": "v2.10.0", "draft": False, "prerelease": False,
                                "author": {"login": "github-actions[bot]"}})


def another_product(job, hub):
    """The repository also releases a website, and its tags sort after ours."""
    if hub["latest"] is None:
        hub["latest"] = "website-7"
        hub["releases"].append({"id": 97, "tag_name": "website-7", "draft": False, "prerelease": False,
                                "author": {"login": "github-actions[bot]"}})


project = new_practice(Later, "2.4.1").folder
wrong = []
for trouble, expected in {
        None: "stable, latest is v2.4.1", leftovers: "stable, latest is v2.4.1",
        unguarded: "nothing, latest is None", spy_in_the_evidence: "stable, latest is v2.4.1",
        somebody_s_draft: "a draft, latest is None", another_workflow_s_draft: "a draft, latest is None",
        draft_changed: "a draft, latest is None", file_added: "a draft, latest is None",
        tag_moved: "a draft, latest is None", no_longer_a_pre_release: "beta, latest is None",
        never_found: "beta, latest is None", changed_outside: "beta, latest is None",
        newer_is_out: "stable, latest is v2.10.0", another_product: "stable, latest is v2.4.1"}.items():
    folder = Path(tempfile.mkdtemp())
    github = GitHub(folder, project, "v2.4.1")
    result = github.release(*([trouble] if trouble else []))
    hub = json.loads(github.state.read_text())
    ours = [r for r in hub["releases"] if r["tag_name"] == "v2.4.1"]
    seen = ["nothing"] + ["a draft" if r["draft"] else "beta" if r["prerelease"] else "stable"
                          for r in ours]
    name, end = trouble.__name__ if trouble else "no trouble", f"{seen[-1]}, latest is {hub['latest']}"
    print(f"{name}: {end}\n    {result}")
    if end != expected:
        wrong.append(f"{name} ended with '{end}' and not with '{expected}'")
    if trouble is None:
        files = sorted(p.name for p in (folder / "assets" / "1").iterdir())
        print(f"    {len(files)} files, from {files[0]} to {files[-1]}")
        command = next(line for line in ours[0]["body"].splitlines() if line[:3] == "gh ")
        there = {**os.environ, "FAKE_GITHUB": str(github.state), "GITHUB_SHA": github.sha,
                 "GITHUB_REF": "refs/tags/v2.4.1", "PATH": f"{folder}/bin:{os.environ['PATH']}"}
        refused = [file for file in files if subprocess.run(
            command.replace("manifest.json", file), shell=True, cwd=folder / "assets" / "1",
            env=there, capture_output=True).returncode]
        print(f"    the notes say: {command}\n    and that says no to {' and '.join(refused)}")
        if refused != ["larkspur-2.4.1-approval.json", "larkspur-2.4.1-evidence.zip"]:
            wrong.append(f"the command in the notes says no to {refused}")
        print("a second run of everything:", github.release(), sep="\n    ")
    shutil.rmtree(folder)
Later.todo[0]()
if wrong:
    sys.exit("\nWRONG  " + "\n       ".join(wrong))
print("\nEverything ended as it should.")
