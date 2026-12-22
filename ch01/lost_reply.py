import shutil, urllib.error, urllib.request
from tiny_bucket import DISK, Bucket, serve, signed_url


class HangsUpOnce(Bucket):
    """Saves the first upload, then drops the connection instead of answering."""
    hung_up = False

    def reply(self, status, body=b""):
        if self.command == "PUT" and status == 200 and not HangsUpOnce.hung_up:
            HangsUpOnce.hung_up = True
            self.connection.close()
        else:
            super().reply(status, body)

    def finish(self):
        try:
            super().finish()
        except (OSError, ValueError):
            pass


def upload_if_absent(url, body):
    request = urllib.request.Request(url, data=body, method="PUT", headers={"If-None-Match": "*"})
    try:
        with urllib.request.urlopen(request) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


shutil.rmtree(DISK, ignore_errors=True)
serve(HangsUpOnce)
key = "larkspur/2.4.1/setup.exe"
for attempt in (1, 2):
    try:
        print("attempt", attempt, upload_if_absent(signed_url("PUT", key, 60), b"installer bytes"))
    except (urllib.error.URLError, ConnectionError) as error:
        print("attempt", attempt, type(error).__name__)
print("in the bucket:", urllib.request.urlopen(signed_url("GET", key, 60)).read().decode())
