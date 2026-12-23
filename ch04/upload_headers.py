"""What Amazon's own tools put into an upload, and what the command says when a name is taken. Nothing leaves this machine.

    python upload_headers.py [/path/to/aws]          needs: pip install botocore awscli

Without a path it uses the `aws` beside this Python. The text speaks of version 2.44.7."""
import base64, hashlib, http.server, os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
import botocore.session
from botocore.config import Config

WANTED = ("if-none-match", "x-amz-sdk-checksum-algorithm", "x-amz-checksum-crc32", "x-amz-checksum-crc64nvme", "x-amz-trailer", "content-md5")
seen = []


class Store(http.server.BaseHTTPRequestHandler):
    """Writes down the headers of every upload, and accepts it unless the name says that it is taken."""
    protocol_version = "HTTP/1.1"

    def do_PUT(self):
        if self.headers.get("Transfer-Encoding") == "chunked":
            size = 1
            while size:
                size = int(self.rfile.readline().split(b";")[0], 16)
                self.rfile.read(size); self.rfile.readline()
        else:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
        seen.append({k.lower(): v for k, v in self.headers.items()})
        no = b"<Error><Code>PreconditionFailed</Code><Message>taken</Message></Error>" if "taken" in self.path else b""
        self.send_response(412 if no else 200); self.send_header("ETag", '"x"')
        self.send_header("Content-Length", str(len(no))); self.end_headers(); self.wfile.write(no)

    def log_message(self, *args):
        pass


print("== a link for uploading: which headers does the signature cover?")
client = botocore.session.get_session().create_client(
    "s3", region_name="us-east-2", aws_access_key_id="AKIAIOSFODNN7EXAMPLE",
    aws_secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", config=Config(signature_version="s3v4"))
known = base64.b64encode(hashlib.sha256(b"installer bytes").digest()).decode()
for what, extra in (("nothing known about the file", {}), ("its hash is known", {"ChecksumSHA256": known}),
                    ("only if the name is free", {"IfNoneMatch": "*"})):
    link = client.generate_presigned_url("put_object", ExpiresIn=900, Params={
        "Bucket": "larkspur-releases", "Key": "releases/2.4.1/setup.exe", **extra})
    print(f"{what:30}", dict(parse_qsl(urlsplit(link).query))["X-Amz-SignedHeaders"])

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Store)
threading.Thread(target=server.serve_forever, daemon=True).start()
env = {k: v for k, v in os.environ.items() if not k.startswith("AWS")} | dict(
    AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x", AWS_DEFAULT_REGION="us-east-1", NO_PROXY="*", no_proxy="*",
    AWS_ENDPOINT_URL=f"http://127.0.0.1:{server.server_address[1]}", AWS_PAGER="",
    PATH=f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}")
tool = sys.argv[1] if len(sys.argv) > 1 else shutil.which("aws", path=env["PATH"])
print("== the command line tool,", subprocess.run([tool, "--version"], env=env, capture_output=True, text=True).stdout.split()[0])
with tempfile.TemporaryDirectory() as home:
    Path(home, "setup.exe").write_bytes(b"installer bytes")
    env["HOME"] = env["USERPROFILE"] = home
    for name in ("setup.exe", "taken.exe"):
        place = ["--bucket", "larkspur-releases", "--key", f"releases/2.4.1/{name}", "--body", "setup.exe"]
        for command in (["s3", "cp", "setup.exe", f"s3://larkspur-releases/releases/2.4.1/{name}"],
                        ["s3", "cp", "setup.exe", f"s3://larkspur-releases/releases/2.4.1/{name}", "--no-overwrite"],
                        ["s3api", "put-object", *place, "--if-none-match", "*"]):
            r = subprocess.run([tool, *command], cwd=home, env=env, capture_output=True, text=True)
            said = (r.stderr.strip() or r.stdout.strip() or "(nothing)").splitlines()[-1][:110] if name == "taken.exe" or r.returncode else ""
            print(f"{name}  {' '.join(command[:2])} {command[-2] if command[-2].startswith('--') else command[-1] if command[-1].startswith('--') else '':16}"
                  f" exit code {r.returncode:3}", {k: v for k, v in seen[-1].items() if k in WANTED} if seen else "sent nothing", said)
            seen.clear()
server.shutdown()
