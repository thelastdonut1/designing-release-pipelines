"""What Amazon's own tools put into an upload. Nothing leaves this machine.
Needs: pip install botocore awscli.  python upload_headers.py"""
import base64, hashlib, http.server, os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
import botocore.session
from botocore.config import Config

WANTED = ("if-none-match", "x-amz-sdk-checksum-algorithm", "x-amz-checksum-crc32", "x-amz-trailer", "content-md5")
seen = []


class Store(http.server.BaseHTTPRequestHandler):
    """Accepts every upload and writes down its headers."""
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
        self.send_response(200); self.send_header("ETag", '"x"')
        self.send_header("Content-Length", "0"); self.end_headers()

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

print("== the command line tool")
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Store)
threading.Thread(target=server.serve_forever, daemon=True).start()
bin = Path(sys.executable).parent
env = dict(os.environ, AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x", AWS_DEFAULT_REGION="us-east-1", NO_PROXY="*", no_proxy="*",
           AWS_ENDPOINT_URL=f"http://127.0.0.1:{server.server_address[1]}", AWS_PAGER="", PATH=f"{bin}{os.pathsep}{os.environ['PATH']}")
with tempfile.TemporaryDirectory() as home:
    Path(home, "setup.exe").write_bytes(b"installer bytes")
    for command in (["s3", "cp", "setup.exe", "s3://larkspur-releases/releases/2.4.1/setup.exe"],
                    ["s3api", "put-object", "--bucket", "larkspur-releases", "--key", "releases/2.4.1/setup.exe",
                     "--body", "setup.exe", "--if-none-match", "*"]):
        subprocess.run([shutil.which("aws", path=env["PATH"]), *command], cwd=home, env=env, check=True, capture_output=True)
        print(f"{' '.join(command[:2]):18}", {k: v for k, v in seen.pop().items() if k in WANTED})
server.shutdown()
