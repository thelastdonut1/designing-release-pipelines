"""Run the commands of release.yml on this machine, job by job, without GitHub.

A folder takes the place of GitHub's artifacts, stand_in.py that of its API, and a small web server that of the
public addresses. The build and the gate are for you to fill in, so two made-up builds deliver the files.
Usage: python rehearse.py [--strange]      (Linux; needs bash and pip install pyyaml)
  --strange   one build also delivers files that would like to be run, such as struct.py, sha256sum and -exec
"""
import http.server, os, shutil, subprocess, sys, tempfile, threading
from fnmatch import fnmatch
from pathlib import Path
import yaml
from stand_in import GitHub, serve

HERE, TAG, COMMIT, REPOSITORY = Path(__file__).resolve().parent, "v2.4.1", "a" * 40, "larkspur/larkspur"
BUILT = {"built-ubuntu-24.04": ["linux-x64.tar.gz"],
         "built-windows-2025": ["win-x64.zip", "setup.exe", "sbom.json", "notes.md"]}
STRANGE = ["struct.py", "json.py", "argparse.py", "sitecustomize.py", "bash", "sha256sum", "find", "-exec", "--check"]


class Public(http.server.BaseHTTPRequestHandler):
    """github.com as a stranger sees it: the files of public releases, and an address that leads to the latest."""
    github = None

    def do_GET(self):
        what, _, rest = self.path.partition("/releases/")[2].partition("/")
        status, body = 404, b""
        if what == "latest" and self.github.latest:
            status = 302
        elif what == "tag":
            status, body = 200, b"a page"
        elif what == "download":
            tag, _, name = rest.partition("/")
            for file in (a for r in self.github.public(tag) for a in r["assets"] if a["name"] == name):
                status, body = 200, self.github.stored[file["id"]]
        self.send_response(status)
        if status == 302:
            self.send_header("Location", f"/{REPOSITORY}/releases/tag/{self.latest()}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def latest(self):
        return self.github.releases[self.github.latest]["tag_name"]

    def log_message(self, *args):
        pass


def deliver(artifacts, strange, trap):
    """What the builds leave behind. The strange files would leave a mark if anything ran or imported them."""
    for name, files in BUILT.items():
        (artifacts / name).mkdir(parents=True)
        for file in files:
            (artifacts / name / f"larkspur-2.4.1-{file}").write_text(f"contents of {file}\n")
    for name in STRANGE if strange else ():
        file = artifacts / "built-ubuntu-24.04" / name
        file.write_text(f"open({str(trap)!r}, 'w')\n" if name.endswith(".py") else f"#!/bin/sh\ntouch {trap}\n")
        file.chmod(0o755)


def use(step, artifacts, work):
    """What the three actions do, as far as release.yml needs it."""
    given = step.get("with", {})
    if step["uses"].startswith("actions/checkout"):
        for file in ("count.py", "publish.py", "outside.py", "expected.txt"):
            shutil.copy(HERE / file, work)
        (work / "notes.md").write_text("Fixes a crash.\n")
    elif step["uses"].startswith("actions/upload-artifact"):
        shutil.copytree(work / given["path"], artifacts / given["name"])
    else:
        found = [a for a in sorted(artifacts.iterdir()) if fnmatch(a.name, given.get("pattern", given.get("name")))]
        for artifact in found:              # a folder for each, unless there is only one
            shutil.copytree(artifact, work / given["path"] / (artifact.name if len(found) > 1 else ""),
                            dirs_exist_ok=True)


def run_job(name, job, artifacts, work, given, values):
    """One job after the other step. Say how it ended."""
    def filled(env):
        for old, new in values.items():
            env = {key: value.replace(old, new) for key, value in env.items()}
        return env

    for step in job["steps"]:
        if "uses" in step:
            use(step, artifacts, work)
            continue
        ran = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]], text=True,
                             cwd=work / step.get("working-directory", ""), capture_output=True,
                             env={**given, **filled(job.get("env", {})), **filled(step.get("env", {}))})
        print(f"{name:8} exit code {ran.returncode}   {' '.join(step['run'].split())[:78]}")
        for line in (ran.stdout + ran.stderr).splitlines():
            print(f"{'':12}{line}")
        if ran.returncode:
            return False
    return True


def main(strange=False):
    jobs = yaml.safe_load((HERE / "release.yml").read_text(encoding="utf-8"))["jobs"]
    github = Public.github = GitHub()
    github.tags[TAG] = COMMIT
    api, web = serve(github), http.server.ThreadingHTTPServer(("127.0.0.1", 0), Public)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    github.base = f"http://127.0.0.1:{api.server_port}"
    given = {"PATH": os.environ["PATH"], "GITHUB_REF_NAME": TAG, "GITHUB_REF_TYPE": "tag", "GITHUB_SHA": COMMIT,
             "GITHUB_REPOSITORY": REPOSITORY, "GITHUB_RUN_ID": "4711", "GITHUB_API_URL": github.base}
    values = {"${{ github.token }}": "dummy", "${{ github.repository }}": REPOSITORY,
              "https://github.com": f"http://127.0.0.1:{web.server_port}"}
    with tempfile.TemporaryDirectory() as folder:
        artifacts, trap = Path(folder) / "artifacts", Path(folder) / "somebody-ran-me"
        deliver(artifacts, strange, trap)
        for name in ("gather", "publish", "look"):
            (Path(folder) / name).mkdir()
            if not run_job(name, jobs[name], artifacts, Path(folder) / name, given, values):
                print("the run stops here")
                break
        print(f"on the server: {github.state()}" + "\nSOMEBODY RAN A STRANGE FILE" * trap.exists())


if __name__ == "__main__":
    main("--strange" in sys.argv)
