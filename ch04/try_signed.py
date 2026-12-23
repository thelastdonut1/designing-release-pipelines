import hashlib, hmac, time
import bucket_signed as b
from wire import call, raw, running

setup = "larkspur/2.4.1/setup.exe"
with running(b.Bucket) as port:
    def show(what, answer):
        print(f"{what:42} {answer[0]} {answer[1].decode()}")

    read = b.signed_link("helpdesk", "GET", setup, 2)
    print("a link:", read)
    show("pipeline  PUT", call(port, "PUT", b.signed_link("pipeline", "PUT", setup, 60), b"installer bytes"))
    show("helpdesk  GET", call(port, "GET", read))
    show("no signature", call(port, "GET", "/" + setup))
    show("the read link, used to write", call(port, "PUT", read, b"other bytes"))
    show("the read link, claiming to be pipeline", call(port, "GET", read.replace("helpdesk", "pipeline")))
    show("a caller nobody knows", call(port, "GET", read.replace("helpdesk", "stranger")))
    time.sleep(3)
    show("the read link, three seconds on", call(port, "GET", read))
    text = f"PUT {b.signed_link('pipeline', 'PUT', setup, 60)} HTTP/1.1\r\nHost: localhost:9000\r\nContent-Length: 15\r\n\r\ninstall"
    print("7 of 15 bytes:", raw(port, text.encode()).decode().split("\r\n")[0], b.OBJECTS)
    show("helpdesk  PUT", call(port, "PUT", b.signed_link("helpdesk", "PUT", setup, 60), b"other bytes"))
    print("now stored:", b.OBJECTS)

print("\n--- the same function without the newlines")


def careless(who, method, name, expires):
    message = f"{who}{method}{name}{expires}".encode()
    return hmac.new(b.SECRETS[who], message, hashlib.sha256).hexdigest()


soon = str(int(time.time()) + 60)
for name, expires in (("larkspur/setup-2.4.12", soon), ("larkspur/setup-2.4.1", "2" + soon)):
    year = int(1970 + int(expires) / 86400 / 365.2425)
    print(f"{name:22} expires={expires:12} year {year}  sig={careless('helpdesk', 'GET', name, expires)[:24]}...",
          f" with newlines {b.sign('helpdesk', 'GET', name, expires)[:12]}...")
