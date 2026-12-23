"""Write down what happened in a run on GitHub, before GitHub forgets it.

    python run_record.py OWNER/REPO RUN_ID --files dist --logs run-logs > run.json

For every attempt: who started it, each job with its result and its steps, the version of the machine image, and the
commit of every action that the job's log says was fetched. For the run as a whole: the commit, the workflow file, and
who approved what. --files adds the hash of each file in a folder, and --logs keeps the raw logs in another.

Run it when the run has ended, and again after each re-run. It asks through GitHub's own tool, `gh`. In a workflow
that takes the permission `actions: read`. What GitHub won't tell is written down as "unknown", never left out, and
the program then ends with 1.
"""
import argparse, hashlib, json, pathlib, re, subprocess, sys

IMAGE = re.compile(r"Image: (\S+)\s*\n\S+ Version: (\S+)")
ACTIONS = [re.compile(r"Download action repository '([^']+)' \(SHA:([0-9a-f]+)\)"),
           re.compile(r"Download immutable action package '([^']+)'(?:.*\n)+?.*Source commit SHA: ([0-9a-f]+)")]
unknown = []


def ask(path):
    """The answer as text, or None if GitHub refuses or no longer has it."""
    done = subprocess.run(["gh", "api", path], capture_output=True)
    if done.returncode == 0:
        return done.stdout.decode("utf-8", errors="replace")
    unknown.append(f"{path}: {done.stderr.decode(errors='replace').strip()}")


def jobs_of(run, attempt):
    """Every job of an attempt, a hundred to a page."""
    found, page = [], 1
    while answer := ask(f"{run}/attempts/{attempt}/jobs?per_page=100&page={page}"):
        jobs = json.loads(answer)["jobs"]
        found += jobs
        if len(jobs) < 100:
            return found
        page += 1
    return None


def about_job(repo, job, keep):
    entry = {"job": job["name"], "result": job["conclusion"]}
    if job["conclusion"] == "skipped":                  # it never had a machine or a log
        return entry
    log = ask(f"{repo}/actions/jobs/{job['id']}/logs")
    if log and keep:
        name = re.sub(r"[^\w.-]+", "_", f"{job['run_id']}-{job['run_attempt']}-{job['name']}")
        (keep / f"{name}.log").write_text(log, encoding="utf-8")
    image = log and IMAGE.search(log)                    # a machine of your own names no image, so take its name
    entry["machine"] = " ".join(image.groups()) if image else job["runner_name"] if log else "unknown"
    entry["actions"] = dict(pair for form in ACTIONS for pair in form.findall(log)) if log else "unknown"
    entry["steps"] = [f"{step['started_at']} to {step['completed_at']} {step['conclusion']}: {step['name']}"
                      for step in job["steps"]]
    return entry


def record(repo, number, keep=None):
    run = f"repos/{repo}/actions/runs/{number}"
    latest = json.loads(ask(run) or sys.exit("\n".join(unknown)))
    if latest["status"] != "completed":
        unknown.append("how it ends, because the run is still going on")
    approvals = ask(f"{run}/approvals")
    about = {
        "run": latest["html_url"],
        "title": latest["display_title"],
        "started_by": latest["event"],
        "workflow": latest["path"],
        "workflows_it_called": {w["path"]: w["sha"] for w in latest["referenced_workflows"]},
        "branch_or_tag": latest["head_branch"],
        "commit": latest["head_sha"],
        "approvals": "unknown" if approvals is None else [
            {"who": a["user"]["login"], "answer": a["state"], "comment": a["comment"],
             "for": [e["name"] for e in a["environments"]]} for a in json.loads(approvals)],
        "attempts": [],
    }
    for n in range(1, latest["run_attempt"] + 1):
        answer, jobs = ask(f"{run}/attempts/{n}"), jobs_of(run, n)
        if answer is None or jobs is None:
            about["attempts"].append({"attempt": n, "result": "unknown"})
            continue
        attempt = json.loads(answer)
        begin = attempt["run_started_at"]
        # A job that was not repeated is listed again, with the times of the attempt in which it ran.
        about["attempts"].append({
            "attempt": n, "who": attempt["triggering_actor"]["login"], "began": begin, "result": attempt["conclusion"],
            "not_repeated": [j["name"] for j in jobs if (j["started_at"] or begin) < begin],
            "jobs": [about_job(f"repos/{repo}", j, keep) for j in jobs if (j["started_at"] or begin) >= begin]})
    return about


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo", metavar="OWNER/REPO")
    p.add_argument("run", type=int, metavar="RUN_ID")
    p.add_argument("--files", type=pathlib.Path, help="a folder with what came out")
    p.add_argument("--logs", type=pathlib.Path, help="a folder for the raw logs")
    args = p.parse_args()
    if args.logs:
        args.logs.mkdir(parents=True, exist_ok=True)
    about = record(args.repo, args.run, args.logs)
    if args.files:
        about["files"] = {f.relative_to(args.files).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
                          for f in sorted(args.files.rglob("*")) if f.is_file()}
    json.dump(about, sys.stdout, indent=1)
    print()
    for line in unknown:
        print("unknown:", line, file=sys.stderr)
    sys.exit(bool(unknown))
