"""Run setup/setup.sh against a simulated S3 (moto), read the settings back, then try to break them.
Needs: pip install awscli 'moto[server,s3]'.  python try_setup.py
The simulator stores the policy but does not evaluate its conditions, so the policy is taken off again before the uploads."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

bin, here = Path(sys.executable).parent, Path(__file__).parent / "setup"
env = dict(os.environ, AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x", AWS_DEFAULT_REGION="us-east-1",
           AWS_ENDPOINT_URL="http://127.0.0.1:46301", NO_PROXY="*", no_proxy="*", AWS_PAGER="",
           PATH=f"{bin}{os.pathsep}{os.environ['PATH']}")
tool = lambda name: shutil.which(name, path=env["PATH"])   # finds .exe and .cmd on Windows too
server = subprocess.Popen([tool("moto_server"), "-H", "127.0.0.1", "-p", "46301"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def aws(*args, quiet=False):
    r = subprocess.run([tool("aws"), "s3api", *args], cwd=here, env=env, capture_output=True, text=True)
    if not quiet:
        print(f"{args[0]:16} {' '.join(args[5:])[:46]:47}", (r.stderr.strip() or "ok").split("operation: ")[-1][:80])
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip().startswith("{") else r.returncode


try:
    time.sleep(4)
    for line in (here / "setup.sh").read_text().splitlines():
        r = subprocess.run([tool("aws"), *line.split()[1:]], cwd=here, env=env, capture_output=True, text=True)
        print(r.returncode, line, r.stderr.strip())
    r, i = ["--bucket", "larkspur-releases"], ["--bucket", "larkspur-internal"]
    print(json.dumps(aws("get-object-lock-configuration", *r, quiet=True)))
    print(json.dumps(aws("get-bucket-versioning", *r, quiet=True)))
    print(json.dumps(aws("get-bucket-lifecycle-configuration", *i, quiet=True)))
    aws("delete-bucket-policy", *r, quiet=True)
    key, latest = ["--key", "releases/2.4.1/setup.exe"], ["--key", "latest.json"]
    aws("put-object", *r, *key, "--body", "lock.json", "--if-none-match", "*")
    aws("put-object", *r, *key, "--body", "expiry.json", "--if-none-match", "*")
    first = aws("list-object-versions", *r, quiet=True)["Versions"][0]["VersionId"]
    aws("delete-object", *r, *key, "--version-id", first)
    aws("delete-object", *r, *key)
    aws("put-object", *r, *key, "--body", "expiry.json", "--if-none-match", "*")
    kept = aws("list-object-versions", *r, quiet=True)
    print("versions kept:", len(kept["Versions"]), "markers:", len(kept.get("DeleteMarkers", [])))
    aws("put-object", *r, *latest, "--body", "lock.json")
    aws("put-object", *r, *latest, "--body", "expiry.json")
finally:
    server.terminate(); server.wait()
