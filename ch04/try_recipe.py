"""The recipe from "Setting one up", from the empty account to the link that has run out, on a server that acts on the rules.

    python try_recipe.py /path/to/versitygw [workflow.yml]

With a workflow file, such as setup/release.yml or Chapter 12's, it runs that file's `publish` job in place of setup/publish.sh.
Needs the Versity S3 gateway (a release from github.com/versity/versitygw, tried with 1.12.0), the aws command, bash, diff
and `pip install cryptography`. Nothing leaves this machine. Two things differ from the text: the account number, and the
second condition in the bucket's policy, s3:ObjectCreationOperation, which this server doesn't know."""
import json, os, re, shlex, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import rsa
from gateway import identity_token, running
from relay import Relay

here = Path(__file__).parent
path = f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"
gateway = sys.argv[1] if len(sys.argv) > 1 else shutil.which("versitygw", path=path)
if not gateway:
    sys.exit("Which gateway? python try_recipe.py /path/to/versitygw")
REPO = "repo:your-org@123456/larkspur@456789"


def fetch(link):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(link) as answer:
            return f"{answer.status} {answer.read().decode()}"
    except urllib.error.HTTPError as no:
        return f"{no.code} {re.search('<Message>(.*?)</Message>', no.read().decode())[1]}"


def run(command, env, cwd):
    if command.startswith(("aws iam", "aws sts")):
        env = env | {"AWS_DEFAULT_REGION": "us-east-1"}      # where this identity service says it is
    return subprocess.run(["bash", "-ec", command], env=env, cwd=cwd, capture_output=True, text=True)


def verdict(r):
    """What a command came to: ok, or the name of the refusal, or its last line."""
    if r.returncode == 0:
        return "ok"
    said = re.search(r"\((\w+)\) when calling the \w+ operation", r.stderr)
    return said[1] if said else (r.stdout + r.stderr).strip().splitlines()[-1]


with tempfile.TemporaryDirectory() as tmp, running(gateway) as (s3, identity):
    home, line = Path(tmp), lambda what, answer: print(f"{what:52} {answer}", flush=True)
    shutil.copytree(here / "setup", home / "setup")
    plain = {k: v for k, v in os.environ.items() if not k.startswith("AWS")}
    plain |= dict(PATH=path, HOME=tmp, USERPROFILE=tmp, NO_PROXY="*", no_proxy="*", AWS_PAGER="", AWS_DEFAULT_REGION="us-east-2",
                  AWS_ENDPOINT_URL_S3=f"http://127.0.0.1:{s3}", AWS_ENDPOINT_URL_IAM=f"http://127.0.0.1:{identity}",
                  AWS_ENDPOINT_URL_STS=f"http://127.0.0.1:{identity}")
    owner = plain | dict(AWS_ACCESS_KEY_ID="owner", AWS_SECRET_ACCESS_KEY="ownersecret")

    print("== the owner sets it up")
    account = json.loads(run("aws sts get-caller-identity", owner, tmp).stdout)["Account"]
    for file in (home / "setup").glob("*.json"):
        rule = json.loads(file.read_text().replace("123456789012", account))
        for statement in rule.get("Statement", []):
            statement.get("Condition", {}).pop("Bool", None)
        file.write_text(json.dumps(rule))
    answers = {}
    for command in re.sub(r" \\\n\s*", " ", (home / "setup/setup.sh").read_text()).splitlines():
        if command.startswith("aws "):
            r = run(command, owner, home / "setup")
            answers[command.split(" --")[0]] = r.stdout
            line(" ".join(shlex.split(command)[1:3]), verdict(r))

    def job(subject, **token):
        """The environment of a GitHub job after the step that borrows the key."""
        (home / "token").write_text(identity_token(subject, **token))
        return plain | dict(AWS_ROLE_ARN=f"arn:aws:iam::{account}:role/larkspur-publish", AWS_ROLE_SESSION_NAME="GitHubActions",
                            AWS_WEB_IDENTITY_TOKEN_FILE=str(home / "token"), VERSION="2.4.1", GITHUB_RUN_ID="1234567")

    print("== who gets the key")
    for what, subject, token in (
            ("our job in the environment release, from main", f"{REPO}:environment:release", {}),
            ("the same job, from release/2.3", f"{REPO}:environment:release", {"ref": "refs/heads/release/2.3"}),
            ("the same job, from another branch", f"{REPO}:environment:release", {"ref": "refs/heads/try-this"}),
            ("the same job, from a tag", f"{REPO}:environment:release", {"ref": "refs/tags/v2.4.1"}),
            ("the same job, in a pull request", f"{REPO}:environment:release", {"ref": "refs/pull/7/merge"}),
            ("our job in the environment signing", f"{REPO}:environment:signing", {}),
            ("our job without an environment", f"{REPO}:ref:refs/heads/main", {}),
            ("the same names, another owner's numbers", "repo:your-org@99/larkspur@77:environment:release", {}),
            ("a token made for another service", f"{REPO}:environment:release", {"audience": "https://example.com"}),
            ("a token that GitHub didn't sign", f"{REPO}:environment:release", {"key": rsa.generate_private_key(65537, 2048)})):
        line(what, verdict(run("aws sts get-caller-identity", job(subject, **token), tmp)))

    print("== without environments, as on GitHub's free plan: another subject in trust.json")
    trust = home / "setup/trust.json"
    printed, again = trust.read_text(), ("aws iam update-assume-role-policy --role-name larkspur-publish "
                                         "--policy-document file://trust.json")
    trust.write_text(printed.replace(":environment:release", ":ref:refs/heads/main"))
    line("send the corrected file", verdict(run(again, owner, home / "setup")))
    for what, ref in (("our job, from main", "refs/heads/main"), ("our job, from another branch", "refs/heads/try-this")):
        line(what, verdict(run("aws sts get-caller-identity", job(f"{REPO}:ref:{ref}", ref=ref), tmp)))
    trust.write_text(printed)
    line("send the first file again", verdict(run(again, owner, home / "setup")))

    print("== the release job")
    release, steps = job(f"{REPO}:environment:release"), [(here / "setup/publish.sh").read_text()]
    if len(sys.argv) > 2:
        import yaml                              # comes with the aws command
        steps = [step["run"] for step in yaml.safe_load(Path(sys.argv[2]).read_text())["jobs"]["publish"]["steps"] if "run" in step]
    dist, name = home / "dist", "larkspur-2.4.1-setup.exe"
    dist.mkdir()
    (dist / name).write_bytes(b"installer bytes"); (dist / "SHA256SUMS").write_bytes(b"e34210a6...  " + name.encode())
    papers = home / "evidence/signatures-sign"            # Chapter 12's job files them in the store for evidence
    papers.mkdir(parents=True); (papers / "signatures.txt").write_text(f"signed e34210a6...  {name}\n")
    relay = Relay(s3, lose=lambda method, where, nth: method == "PUT" and where.endswith("setup.exe") and nth == 1)

    def publish(what, env=release):
        for old in ("stored", "filed"):          # a new machine each time
            shutil.rmtree(home / old, ignore_errors=True)
        relay.seen.clear()
        for step in steps:
            r = run(step, env | {"AWS_ENDPOINT_URL_S3": relay.url}, tmp)
            if r.returncode:
                break
        line(what, "ok" if r.returncode == 0 else "STOPS")
        for method, where, _, status, lost in relay.seen:
            if method == "PUT":
                print(f"    PUT {where.split('/', 2)[2]:42} {status}{'  (reply lost)' if lost else ''}")
        if r.returncode:
            print("   ", r.stdout.strip().splitlines()[-1])

    publish("the upload lines, with one reply lost")
    publish("the job runs again, same files")
    (dist / name).write_bytes(b"rebuilt\0other bytes")
    publish("the job runs again, other files")

    print("== with the release job's key")
    there = f"--bucket larkspur-releases --key releases/2.4.1/{name}"
    version = json.loads(run("aws s3api list-object-versions --bucket larkspur-releases", owner, tmp).stdout)["Versions"][-1]["VersionId"]
    (home / "test.txt").write_text("test\n")
    attempts = [l.removesuffix(" || true") for l in (here / "setup/break.sh").read_text().splitlines() if l.startswith("aws ")]
    for what, command in (
            *zip(("upload without the header", "delete the file", "take the rule off"), attempts, strict=True),
            ("delete the version underneath", f"aws s3api delete-object {there} --version-id {version}"),
            ("change the lock", "aws s3api put-object-lock-configuration --bucket larkspur-releases "
                                "--object-lock-configuration file://setup/lock.json"),
            ("replace latest.json", "aws s3 cp dist/SHA256SUMS s3://larkspur-releases/latest.json --no-progress"),
            ("replace latest.json again", "aws s3 cp dist/SHA256SUMS s3://larkspur-releases/latest.json --no-progress"),
            ("add a report to the evidence", 'aws s3api put-object --bucket larkspur-evidence --key 2.4.1/tests.txt '
                                             '--body dist/SHA256SUMS --if-none-match "*"'),
            ("change the report", 'aws s3api put-object --bucket larkspur-evidence --key 2.4.1/tests.txt '
                                  '--body dist/SHA256SUMS --if-none-match "*"'),
            ("delete the report", "aws s3api delete-object --bucket larkspur-evidence --key 2.4.1/tests.txt")):
        line(what, verdict(run(command, release, tmp)))
    line("the owner deletes the version underneath", verdict(run(f"aws s3api delete-object {there} --version-id {version}", owner, tmp)))

    print("== the help desk")
    key = json.loads(answers["aws iam create-access-key"])["AccessKey"]
    (home / ".aws").mkdir(exist_ok=True)
    (home / ".aws/credentials").write_text(f"[helpdesk]\naws_access_key_id = {key['AccessKeyId']}\n"
                                           f"aws_secret_access_key = {key['SecretAccessKey']}\n")
    link = run(f"aws s3 presign s3://larkspur-releases/releases/2.4.1/{name} --expires-in 5 --profile helpdesk", plain, tmp).stdout.strip()
    line("the link", fetch(link))
    line("the address without the signature", fetch(link.split("?")[0]))
    time.sleep(6)
    line("the link, six seconds on", fetch(link))
    line("upload with the help desk's key", verdict(run(f'aws s3api put-object {there} --body dist/{name} --if-none-match "*" '
                                                         "--profile helpdesk", plain, tmp)))
    link = run(f"aws s3 presign s3://larkspur-releases/releases/2.4.1/{name} --expires-in 259200 --profile helpdesk", plain, tmp).stdout.strip()
    line("a link for three days", fetch(link))
    line("the help desk's key is deleted", verdict(run(f"aws iam delete-access-key --user-name larkspur-helpdesk "
                                                       f"--access-key-id {key['AccessKeyId']}", owner, tmp)))
    line("the same link", fetch(link))
