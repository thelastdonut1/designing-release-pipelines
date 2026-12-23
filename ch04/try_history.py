import tiny_bucket as b
from wire import call, running

setup = "larkspur/2.4.1/setup.exe"
with running(b.Bucket) as port:
    b.RULES.append(("allow", "pipeline", "DELETE", "larkspur/"))

    def show(what, who, method, body=None, **headers):
        status, text = call(port, method, b.signed_link(who, method, setup, 60), body, **headers)
        print(f"{what:32} {status} {text.decode()}")

    show("PUT", "pipeline", "PUT", b"installer bytes")
    show("PUT, If-None-Match: *", "pipeline", "PUT", b"other bytes", If_None_Match="*")
    show("PUT", "pipeline", "PUT", b"other bytes")
    show("DELETE", "pipeline", "DELETE")
    show("GET", "helpdesk", "GET")
    print("HISTORY:", b.HISTORY[setup])
    b.HISTORY[setup].pop()
    show("GET, once the marker is removed", "helpdesk", "GET")
    show("DELETE", "pipeline", "DELETE")
    show("PUT, If-None-Match: *", "pipeline", "PUT", b"third bytes", If_None_Match="*")
