"""Put the step that moves `latest.json` behind the upload lines of the three release files.
Release 2.4.1, then a fix for an old version, then 2.10.0, and start the run of 2.4.1 again.

    python try_pointer.py ../ch12/after/larkspur.yml

The step for GitLab and Jenkins comes from Chapter 12's workflow, the one for Azure from
`latest-azure.sh`. It needs what `try_uploads.py` needs.
"""
import json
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

from moto.server import ThreadedMotoServer

import try_uploads as jobs

VERSIONS = "2.4.1", "2.3.9", "2.10.0", "2.4.1"
PRINTF = """printf '{"version": "%s"}' "$VERSION" > latest.json"""


def chapter_12(workflow: str) -> str:
    text = Path(workflow).read_text(encoding="utf-8")
    return re.search(r"- run: \| # the pointer moves last.*?\n(.*?)(?=\n      - run:)", text, re.S)[1]


def in_a_jenkinsfile(step: str) -> str:
    """What the shell gets of a '''string'''. Groovy 4.0.33 gave us the same text."""
    return step.replace("\\\n", "").replace('\\"', '"')


def release(job: tuple, step: str, look: str, folder: Path) -> None:
    shell, script, env = job
    for version in VERSIONS:
        jobs.build(folder, f"the build of {version}")
        env = env | {"VERSION": version, "CI_COMMIT_TAG": f"v{version}",
                     "CI_PIPELINE_ID": str(time.time_ns())}
        done = jobs.run(shell, f"{script.rstrip()}\n{step}", env, folder)
        latest = jobs.run(["sh", "-c"], look, env, folder).stdout.strip()
        try:
            json.loads(latest)
        except ValueError:
            latest += "   <- not JSON"
        print(f"  {version:7} exit code {done.returncode}   latest.json: {latest}")


def amazon(step: str, folder: Path) -> None:
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    url = "http://127.0.0.1:%d" % server.get_host_and_port()[1]
    fixed = re.sub(r'echo "\{.*', lambda _: PRINTF, step)
    for title, job, lines in (("GitLab, Chapter 12's step", jobs.gitlab, step),
                              ("Jenkins, Chapter 12's step", jobs.jenkins, in_a_jenkinsfile(step)),
                              ("Jenkins, with printf", jobs.jenkins, in_a_jenkinsfile(fixed))):
        for method, path in jobs.EMPTY:
            urllib.request.urlopen(urllib.request.Request(f"{url}/{path}", method=method))
        shell, script, env = job(folder / "token")
        print(title)
        release((shell, script, env | {"AWS_ENDPOINT_URL": url}), lines,
                "aws s3 cp s3://larkspur-releases/latest.json -", folder)
    server.stop()


def microsoft(folder: Path) -> None:
    port = 30000 + os.getpid() % 20000
    azurite = subprocess.Popen([shutil.which("azurite-blob"), "--blobPort", str(port), "--silent",
                                "--inMemoryPersistence", "--skipApiVersionCheck",
                                "--disableTelemetry"], cwd=folder,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(5)
        shell, script, env = jobs.azure(port)
        for name in "releases", "pointers":
            jobs.run(shell, f"az storage container create --name {name}", env, folder)
        step = (jobs.HERE / "latest-azure.sh").read_text()
        print("Azure DevOps, latest-azure.sh")
        release((shell, script, env), step.replace("--auth-mode login --account-name larkspur", ""),
                "az storage blob download --container-name pointers --name latest.json --file got "
                "--overwrite > /dev/null && cat got", folder)
    finally:
        azurite.terminate()
        azurite.wait()


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as folder:
        amazon(chapter_12(sys.argv[1]), Path(folder))
        microsoft(Path(folder))
