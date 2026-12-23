"""How far back may a copy go? Three rules, and two days on which the rule matters.

2.4.1 has a hole and carries security number 3. 2.4.2 closes the hole and carries 4.
2.4.3 is the next ordinary release and carries 4 as well.
"""


class Refused(Exception):
    pass


def install(state: dict, release: dict) -> str:
    if release["security"] < state["floor"]:
        raise Refused(f"refused, still on {state['runs']}")
    state["runs"] = release["version"]
    return f"runs {release['version']}"


def confirm(state: dict, release: dict) -> None:
    """The release has shown that it is well. Not before that may it raise the floor."""
    state["floor"] = max(state["floor"], release["floor"])


def live_through(state: dict, *releases: dict) -> None:
    for release in releases:
        install(state, release)
        confirm(state, release)


def go_back(state: dict, release: dict) -> str:
    try:
        return install(state, release)
    except Refused as why:
        return str(why)


print(f"{'who raises the floor to 4':29}{'2.4.2 is bad: you order 2.4.1':31}after 2.4.3, a stick has 2.4.1")
for rule, raised_by in (("nobody", None), ("2.4.2, together with the fix", "2.4.2"), ("2.4.3, one release later", "2.4.3")):
    history = [{"version": version, "security": security, "floor": 3}
               for version, security in (("2.4.1", 3), ("2.4.2", 4), ("2.4.3", 4))]
    for release in history:
        if raised_by and release["version"] >= raised_by:
            release["floor"] = 4
    results = []
    for lived in (history[:2], history):
        state = {"runs": None, "floor": 0}                # in state.json, outside every slot
        live_through(state, *lived)
        results.append(go_back(state, history[0]))
    print(f"{rule:29}{results[0]:31}{results[1]}")
