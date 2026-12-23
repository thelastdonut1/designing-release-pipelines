"""Read a list, append a line, write it back with If-Match, start over on any error. One reply is lost.

Usage: python append_loop.py      (needs pip install awscli in the same environment)
"""
import hashlib, os, shutil, subprocess, sysconfig, tempfile, threading, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class B(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"; data=b"old-line\n"; lose=True; log=[]
    def tag(self): return '"'+hashlib.md5(B.data).hexdigest()+'"'
    def do_GET(self):
        B.log.append("GET 200"); self.send_response(200); self.send_header("ETag",self.tag()); self.send_header("Content-Length",str(len(B.data))); self.end_headers(); self.wfile.write(B.data)
    def do_PUT(self):
        body=self.read()
        if self.headers.get("If-Match") and self.headers["If-Match"].strip('"')!=self.tag().strip('"'):
            B.log.append("PUT 412"); m=b"<Error><Code>PreconditionFailed</Code><Message>x</Message></Error>"
            self.send_response(412); self.send_header("Content-Length",str(len(m))); self.end_headers(); self.wfile.write(m); return
        B.data=body
        if B.lose:
            B.lose=False; B.log.append("PUT 200 (reply lost)"); self.close_connection=True; self.connection.shutdown(2); return
        B.log.append("PUT 200"); self.send_response(200); self.send_header("ETag",self.tag()); self.send_header("Content-Length","0"); self.end_headers()
    def read(self):
        if self.headers.get("Transfer-Encoding"):
            out=b""
            while True:
                size=int(self.rfile.readline().split(b";")[0],16)
                if not size:
                    while self.rfile.readline().strip(): pass
                    return out
                out+=self.rfile.read(size); self.rfile.readline()
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))
    def log_message(self,*a): pass
s=ThreadingHTTPServer(("127.0.0.1",0),B); threading.Thread(target=s.serve_forever,daemon=True).start()
env={**os.environ,"AWS_ACCESS_KEY_ID":"t","AWS_SECRET_ACCESS_KEY":"t","AWS_DEFAULT_REGION":"us-east-1","NO_PROXY":"127.0.0.1","AWS_REQUEST_CHECKSUM_CALCULATION":"when_required","AWS_EC2_METADATA_DISABLED":"true"}
aws=[shutil.which("aws",path=sysconfig.get_path("scripts")),"--endpoint-url",f"http://127.0.0.1:{s.server_port}","s3api"]
def attempt():
    with tempfile.TemporaryDirectory() as d:
        f=os.path.join(d,"m")
        g=subprocess.run(aws+["get-object","--bucket","b","--key","manifests.txt",f],env=env,capture_output=True,text=True)
        etag=json.loads(g.stdout)["ETag"]
        open(f,"ab").write(b"new-line\n")
        p=subprocess.run(aws+["put-object","--body",f,"--bucket","b","--key","manifests.txt","--if-match",etag],env=env,capture_output=True,text=True)
        return p.returncode, p.stderr.strip()[-160:]
for n in range(1,5):
    r=attempt(); print("attempt",n,r)
    if r[0]==0: break
print(B.log); print(B.data.decode())
