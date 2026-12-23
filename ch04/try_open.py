import bucket_open as b
from wire import raw, running

PUT = b"""PUT /larkspur/2.4.1/setup.exe HTTP/1.1
Host: localhost:9000
Content-Length: 15

installer bytes""".replace(b"\n", b"\r\n")
GET = b"GET /larkspur/2.4.1/setup.exe HTTP/1.1\r\nHost: localhost:9000\r\n\r\n"

with running(b.Bucket) as port:
    for text in (PUT, GET):
        print("\n".join("> " + line for line in text.decode().split("\r\n")))
        print("\n".join("< " + line for line in raw(port, text).decode().split("\r\n")))
        print()
    print(b.OBJECTS)
    print("--- an upload that dies after 7 of 15 bytes")
    print(raw(port, PUT[:-8]).decode().split("\r\n")[0])
    print(b.OBJECTS)
