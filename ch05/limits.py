"""Tools that delete, yank or move pointers, with a limit on each. Usage: python limits.py

The shelf is a dictionary with one folder per version. `announced` is the list of releases that were
ever made public, which is the record that says what must stay.
"""
MOST = 3                                    # folders one run may delete without asking


class Stop(Exception):
    pass


def number(version):
    return tuple(int(part) for part in version.split("."))


def sweep(shelf, announced, most=MOST):
    """Delete the folders that no announced release accounts for, but never many at once."""
    doomed = sorted(set(shelf["folders"]) - set(announced), key=number)
    if len(doomed) > most:
        raise Stop(f"{len(doomed)} folders is more than {most}")
    if shelf["latest"] in doomed:
        raise Stop(f"latest points at {shelf['latest']}")
    for version in doomed:
        shelf["folders"].remove(version)
    return f"deleted {', '.join(doomed) or 'nothing'}"


def move(shelf, version, back=False):
    """Point latest at a version that exists, and only forward unless somebody insists."""
    if version not in shelf["folders"]:
        raise Stop(f"there is no {version}")
    if number(version) < number(shelf["latest"]) and not back:
        raise Stop(f"that is backwards from {shelf['latest']}")
    shelf["latest"] = version
    return f"latest is {version}"


def withdraw(shelf, version):
    if shelf["latest"] == version:
        raise Stop("latest points at it")
    shelf["folders"].remove(version)
    return f"{version} is gone"


def attempt(title, tool, *arguments):
    try:
        said = tool(*arguments)
    except Stop as reason:
        said = f"refused: {reason}"
    print(f"{title:42} {said}")


if __name__ == "__main__":
    releases = [f"2.{minor}.{patch}" for minor in range(1, 5) for patch in range(10)]    # forty of them
    shelf = {"folders": releases + ["2.5.0"], "latest": "2.4.9"}                          # 2.5.0 died half-way
    attempt("sweep, 40 releases on the list", sweep, shelf, releases)
    attempt("sweep, but the list came back empty", sweep, shelf, [])
    attempt("point latest at 2.4.1", move, shelf, "2.4.1")
    attempt("withdraw 2.4.9", withdraw, shelf, "2.4.9")
