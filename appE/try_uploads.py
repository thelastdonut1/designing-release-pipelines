"""Run the upload lines of the three release files against stand-ins for S3 and Azure Blob
Storage: a release, the same files again, and what must not pass.

    pip install "moto[server]" pyyaml azure-cli
    npm install --global azurite
    python try_uploads.py

It needs `bash`, the AWS command line version 2 (`aws`), Azure's (`az`) and `azurite-blob` on the
PATH. The login is only half tested. The stand-in for Amazon's token service gives a key to
anybody, and Azurite is opened with its public test key in place of `--auth-mode login`.
"""
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml
from moto.server import ThreadedMotoServer

HERE = Path(__file__).parent
AZURITE = ("DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=Eby8vdM02xNOcqF"
           "lqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
           "BlobEndpoint=http://127.0.0.1:{port}/devstoreaccount1;")
LOCAL = {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
EMPTY = ("POST", "moto-api/reset"), ("PUT", "larkspur-releases"), ("PUT", "larkspur-builds")


def gitlab(token: Path) -> tuple[list, str, dict]:
    """GitLab stops at the first line of `script` that fails, and `set -e` does the same.
    Two jobs, each on a machine of its own, so nothing in `dist/` reaches the second one."""
    jobs = yaml.safe_load((HERE / "gitlab-ci.yml").read_text())
    both = jobs[".amazon"]
    lines = []
    for name in "hand-over", "publish":
        role = jobs[name]["variables"]["AWS_ROLE_ARN"]
        lines += [f"export AWS_ROLE_ARN={role}", *both["before_script"], *jobs[name]["script"]]
        if name == "hand-over":
            lines.append("rm -r dist")
    return ["bash", "-ec"], "\n".join(lines).replace("/tmp/token", str(token)), {
        **both["variables"], **jobs["publish"]["variables"], "AWS_TOKEN": "a.b.c",
        "AWS_WEB_IDENTITY_TOKEN_FILE": str(token)}


def jenkins(token: Path) -> tuple[list, str, dict]:
    """The step `sh` runs with -xe, and Groovy joins the lines that end in a backslash."""
    text = (HERE / "Jenkinsfile").read_text()
    token.write_text("a.b.c")
    env = dict(re.findall(r"^ *(AWS_\w+) = '(.*)'$", text, re.M))
    script = re.search(r"sh '''(.*?)'''", text, re.S)[1].replace("\\\n", "")
    return ["sh", "-ec"], script, env | {"VERSION": "2.4.1",
                                         "AWS_WEB_IDENTITY_TOKEN_FILE": str(token)}


def azure(port: int) -> tuple[list, str, dict]:
    """The task starts `bash` without -e. The script has to say so itself."""
    stages = yaml.safe_load((HERE / "azure-pipelines.yml").read_text())["stages"]
    script = stages[1]["jobs"][0]["steps"][-1]["inputs"]["inlineScript"]
    script = script.replace("--auth-mode login --account-name larkspur", "")
    return ["bash", "-c"], script, {
        "VERSION": "2.4.1", "AZURE_STORAGE_CONNECTION_STRING": AZURITE.format(port=port),
        "AZURE_CORE_COLLECT_TELEMETRY": "no", "AZURE_CORE_ONLY_SHOW_ERRORS": "yes"}


def build(folder: Path, text: str, names=("larkspur-setup.exe", "larkspur-win-x64.zip")) -> None:
    """A new machine: nothing in the folder but what the build job has handed over."""
    if (folder / "stored").is_symlink():
        (folder / "stored").unlink()
    for old in "dist", "stored":
        shutil.rmtree(folder / old, ignore_errors=True)
    (folder / "dist").mkdir()
    for name in names:
        (folder / "dist" / name).write_text(f"{name}, {text}")


def run(shell: list, script: str, env: dict, folder: Path) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("AWS_", "AZURE_STORAGE"))}
    return subprocess.run([*shell, script], cwd=folder, text=True, capture_output=True,
                          env=clean | LOCAL | {"HOME": str(folder)} | env)


def rehearse(title: str, shell: list, script: str, env: dict, folder: Path) -> None:
    print(title)
    (folder / "secret").write_text("what this job must not give away")
    (folder / "tools").mkdir(exist_ok=True)
    for version, case, text, names in (
            ("2.4.1", "a release", "build 1", None),
            ("2.4.1", "the same files again", "build 1", None),
            ("2.4.1", "the same version, built again", "build 2", None),
            ("2.4.1", "a file that wasn't there before", "build 1", ("new.msi",)),
            ("2.4.2", "no files at all", "", ()),
            ("2.4.3", "a link to one of its secrets", "build 1", None),
            ("2.4.4", "a link beside dist/", "build 1", None)):
        env = env | {"VERSION": version, "CI_COMMIT_TAG": f"v{version}",
                     "CI_PIPELINE_ID": str(time.time_ns())}
        build(folder, text, *([names] if names is not None else []))
        if case == "a link to one of its secrets":
            (folder / "dist" / "notes.txt").symlink_to(folder / "secret")
        if case == "a link beside dist/":
            (folder / "stored").symlink_to(folder / "tools")
        done = run(shell, script, env, folder)
        print(f"  {case:34} {'passes' if done.returncode == 0 else 'stops'}")


def amazon(folder: Path) -> None:
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    url = "http://127.0.0.1:%d" % server.get_host_and_port()[1]
    for title, job in ("gitlab-ci.yml", gitlab), ("Jenkinsfile", jenkins):
        for method, path in EMPTY:
            urllib.request.urlopen(urllib.request.Request(f"{url}/{path}", method=method))
        shell, script, env = job(folder / "token")
        rehearse(title, shell, script, env | {"AWS_ENDPOINT_URL": url}, folder)
    print("which login the AWS command line picks")
    old = {"AWS_ACCESS_KEY_ID": "AKIAFORGOTTEN0000000", "AWS_SECRET_ACCESS_KEY": "x"}
    for case, more in ("token and role", {}), ("token, role and a forgotten key", old):
        done = run(shell, "aws configure list | grep access_key",
                   env | {"AWS_ENDPOINT_URL": url} | more, folder)
        print(f"  {case:34} {done.stdout.split(':')[2].strip()}")
    server.stop()


def microsoft(folder: Path) -> None:
    port = 30000 + os.getpid() % 20000
    azurite = subprocess.Popen([shutil.which("azurite-blob"), "--blobPort", str(port), "--silent",
                                "--inMemoryPersistence", "--skipApiVersionCheck",
                                "--disableTelemetry"], cwd=folder,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(5)
        shell, script, env = azure(port)
        made = run(shell, "az storage container create --name releases", env, folder)
        assert made.returncode == 0, made.stderr
        rehearse("azure-pipelines.yml", shell, script, env, folder)
    finally:
        azurite.terminate()
        azurite.wait()


if __name__ == "__main__":
    aws = subprocess.run(["aws", "--version"], capture_output=True, text=True).stdout.split()[0]
    if not aws.startswith("aws-cli/2"):
        sys.exit(f"needs version 2 of the AWS command line, and the PATH leads to {aws}")
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as folder:
        amazon(Path(folder))
        microsoft(Path(folder))
