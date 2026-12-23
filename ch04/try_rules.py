import collections, concurrent.futures
import bucket_rules as b
from wire import call, running

setup, symbols = "larkspur/2.4.1/setup.exe", "larkspur/symbols/2.4.1.pdb"
with running(b.Bucket) as port:
    def attempt(who, method, name, body=None):
        status, text = call(port, method, b.signed_link(who, method, name, 60), body)
        print(f"{who:9} {method}  {name:28} {status} {text.decode()}")

    attempt("pipeline", "PUT", setup, b"installer bytes")
    attempt("pipeline", "PUT", symbols, b"debug symbols")
    attempt("helpdesk", "GET", setup)
    attempt("helpdesk", "GET", symbols)
    attempt("helpdesk", "PUT", setup, b"other bytes")
    attempt("pipeline", "GET", setup)
    link = b.signed_link("helpdesk", "GET", setup, 60)
    rule = b.RULES.pop(1)
    print("a link handed out before the rule was withdrawn:", *call(port, "GET", link))
    b.RULES.insert(1, rule)
    print("the last job runs again:")
    attempt("pipeline", "PUT", setup, b"other bytes")
    print("stored:", b.OBJECTS[setup])

    def race(title, name, **headers):
        def upload(n):
            link = b.signed_link("pipeline", "PUT", name, 60)
            return n, call(port, "PUT", link, f"upload {n}".encode(), **headers)[0]
        with concurrent.futures.ThreadPoolExecutor(20) as pool:
            answers = list(pool.map(upload, range(20)))
        counts = collections.Counter(status for _, status in answers)
        winners = [n for n, status in answers if status == 200]
        print(f"{title:26} " + ", ".join(f"{n} answered {s}" for s, n in sorted(counts.items()))
              + f"; stored: {b.OBJECTS[name].decode()}")
        assert len(winners) == 20 or b.OBJECTS[name] == f"upload {winners[0]}".encode()

    race("plain", "larkspur/plain")
    race("with If-None-Match: *", "larkspur/careful", If_None_Match="*")
