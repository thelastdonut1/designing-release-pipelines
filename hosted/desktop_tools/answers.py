"""Compare what happens with what was written down before the first run."""
surprises = []


def title(text: str):
    print(f"\n## {text}", flush=True)


def check(what: str, expected, happened):
    good = happened == expected
    print(f"{'as expected' if good else 'SURPRISE   '} {what}: {happened}" + ("" if good else f"\n            expected: {expected}"), flush=True)
    if not good:
        surprises.append(what)


def look(what: str, happened):
    """Nobody made a forecast for this one."""
    print(f"            {what}: {happened}", flush=True)
