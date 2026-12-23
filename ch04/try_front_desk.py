"""One bucket, two customers: who gets a link, and what cutting one off does and doesn't do."""
import time
from unittest import mock
import tiny_bucket as b
from front_desk import CUSTOMERS, front_desk
from wire import call, running

setup, beta = "larkspur/2.4.1/setup.exe", "larkspur/2.5.0-beta/setup.exe"
with running(b.Bucket) as port:
    for name, body in ((setup, b"installer bytes"), (beta, b"beta bytes")):
        call(port, "PUT", b.signed_link("pipeline", "PUT", name, 60), body)

    def show(what, code, name):
        status, link = front_desk(code, name)
        answer = ""
        if link:
            got, body = call(port, "GET", link)
            answer = f", and the bucket answers {got} {body.decode()}"
        print(f"{what:34} {status}{answer}")
        return link

    show("23 asks for 2.4.1", "code-23", setup)
    show("23 asks for the beta", "code-23", beta)
    old = show("17 asks for the beta", "code-17", beta)
    CUSTOMERS["code-17"].remove("larkspur/2.5.0-beta/")
    print("(17 leaves the beta: one entry is removed)")
    show("17 asks for the beta", "code-17", beta)
    status, body = call(port, "GET", old)
    print(f"{'17 uses the link from before':34} {status} {body.decode()}")
    later = time.time() + 301                    # move the bucket's clock instead of waiting
    with mock.patch.object(b.time, "time", lambda: later):
        status, body = call(port, "GET", old)
    print(f"{'the same link, five minutes on':34} {status} {body.decode()}")
