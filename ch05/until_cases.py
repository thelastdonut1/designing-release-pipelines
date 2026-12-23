"""Does `until` end in the right place, whatever the looks and the requests are told?

Each case is a script: what the looks find, one after the other, and what becomes of each request.
Usage: python until_cases.py      (exits with 1 if a case ends anywhere else than it should)
"""
import sys
from publish import Refused, Unknown, until

CASES = [("the goal is reached already", "yes", "", "done"),
         ("nothing goes wrong", "no yes", "done", "done"),
         ("the request is lost", "no no yes", "silence done", "done"),
         ("the work is done, the reply is lost", "no yes", "silence", "done"),
         ("the work is done, but the next look doesn't show it", "no no yes", "done", "done"),
         ("our own earlier attempt gets in the way", "no yes", "refused", "done"),
         ("the same, and the next look isn't answered", "no silence yes", "refused", "done"),
         ("a clear no", "no no", "refused", "refused"),
         ("a clear no, and the next look isn't answered", "no silence no", "refused", "refused"),
         ("the look itself says stop", "refused refused", "", "refused"),
         ("nobody ever answers", "silence " * 6, "", "unknown")]


def play(looks, requests):
    looks, requests, count = iter(looks.split()), iter(requests.split()), [0, 0]

    def answer(script, which):
        count[which] += 1
        said = next(script)
        if said in ("silence", "refused"):
            raise Unknown(said) if said == "silence" else Refused(said)
        return said == "yes"

    try:
        until(lambda: answer(looks, 0), lambda: answer(requests, 1), wait=0)
        return "done", *count
    except (Refused, Unknown) as error:
        return type(error).__name__.lower(), *count
    except StopIteration:                   # the script has nothing for a request that shouldn't be sent
        return "one request too many", *count


if __name__ == "__main__":
    wrong = 0
    for title, looks, requests, expected in CASES:
        end, looked, sent = play(looks, requests)
        wrong += end != expected
        print(f"{title:52} {looked} looks, {sent} requests   {end}" + "   WRONG" * (end != expected))
    sys.exit(wrong > 0)
