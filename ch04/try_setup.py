"""Run setup/setup.sh against a simulated Amazon (moto), read the settings back, then try what the simulator can check.

    python try_setup.py          needs: pip install awscli 'moto[server,s3,iam,sts]'

moto stores every rule and doesn't act on the conditions in them, so the bucket's policy is taken off again before the uploads,
and try_recipe.py has the test of the refusals. What only this one shows: the lifecycle rule is taken, and a deleted name is free."""
import json, os, re, shlex, shutil, socket, subprocess, sys, time
from pathlib import Path

here = Path(__file__).parent / "setup"
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
env = {k: v for k, v in os.environ.items() if not k.startswith("AWS")} | dict(
    AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x", AWS_DEFAULT_REGION="us-east-2", AWS_PAGER="", NO_PROXY="*", no_proxy="*",
    AWS_ENDPOINT_URL=f"http://127.0.0.1:{port}", PATH=f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}")
tool = lambda name: shutil.which(name, path=env["PATH"])   # finds .exe and .cmd on Windows too


def aws(command, show=True):
    r = subprocess.run([tool("aws"), *shlex.split(command)], cwd=here, env=env, capture_output=True, text=True)
    if show:
        what = re.sub(r"--(bucket|key|body) ", "", command.split(" --policy")[0])
        print(f"{what[:84]:85}", (r.stderr.strip() or "ok").split("operation: ")[-1][:60])
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip().startswith("{") else r.returncode


server = subprocess.Popen([tool("moto_server"), "-H", "127.0.0.1", "-p", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.2)
    print("== setup.sh")
    for command in re.sub(r" \\\n\s*", " ", (here / "setup.sh").read_text()).splitlines():
        if command.startswith("aws "):
            aws(command[4:])

    print("== read back")
    for question in ("s3api get-object-lock-configuration --bucket larkspur-releases", "s3api get-bucket-versioning --bucket larkspur-releases",
                     "s3api get-object-lock-configuration --bucket larkspur-evidence", "s3api get-bucket-versioning --bucket larkspur-builds",
                     "s3api get-bucket-lifecycle-configuration --bucket larkspur-builds", "iam list-role-policies --role-name larkspur-publish"):
        print(question.split()[1], question.split()[-1], json.dumps(aws(question, show=False)))
    role = aws("iam get-role --role-name larkspur-publish", show=False)["Role"]
    print("the role can be borrowed for", role["MaxSessionDuration"], "seconds, with the rule in trust.json:",
          role["AssumeRolePolicyDocument"] == json.loads((here / "trust.json").read_text()))

    print("== one name, without the bucket's policy")
    aws("s3api delete-bucket-policy --bucket larkspur-releases", show=False)
    name = "--bucket larkspur-releases --key releases/2.4.1/setup.exe"
    aws(f's3api put-object {name} --body lock.json --if-none-match "*"')
    aws(f's3api put-object {name} --body expiry.json --if-none-match "*"')
    first = aws("s3api list-object-versions --bucket larkspur-releases", show=False)["Versions"][0]["VersionId"]
    aws(f"s3api delete-object {name} --version-id {first}")
    aws(f"s3api delete-object {name}")
    aws(f's3api put-object {name} --body expiry.json --if-none-match "*"')
    kept = aws("s3api list-object-versions --bucket larkspur-releases", show=False)
    print("versions kept:", len(kept["Versions"]), "markers:", len(kept.get("DeleteMarkers", [])))
finally:
    server.terminate(); server.wait()
