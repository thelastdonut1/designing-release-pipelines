import shutil, time, urllib.error, urllib.request
from tiny_bucket import DISK, serve, signed_url


def call(method, url, body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, method=method)) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


shutil.rmtree(DISK, ignore_errors=True)
serve()
key = "larkspur/2.4.1/setup.exe"
write_link, read_link = signed_url("PUT", key, 60), signed_url("GET", key, 2)
plain_link = f"http://127.0.0.1:9000/{key}"

print("upload with a signed link  ", call("PUT", write_link, b"installer bytes"))
print("download with no signature ", call("GET", plain_link))
print("download with a signed link", call("GET", read_link))
print("write using the read link  ", call("PUT", read_link, b"other bytes"))
print("ask for a different file   ", call("GET", read_link.replace("2.4.1", "2.4.0")))
print("give the link more time    ", call("GET", read_link.replace("expires=", "expires=9")))
time.sleep(3)
print("same link, three seconds on", call("GET", read_link))
