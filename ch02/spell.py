"""One version, written the way each reader needs it, and a check that every reader then agrees.

    python spell.py               run it where which_is_newest.py works (npm semver, packaging, dpkg)
"""
from which_is_newest import dpkg, npm, pip


def spellings(version: str, build: int) -> dict[str, str]:
    """Write one version, such as 2.10.0-rc.2, the way each reader needs it."""
    core, _, candidate = version.partition("-rc.")
    major, minor, patch, rc = (int(part) for part in [*core.split("."), candidate or 0])
    if version != f"{major}.{minor}.{patch}" + (f"-rc.{rc}" if candidate else ""):
        raise ValueError(f"{version}: leading zeros or stray characters")
    if major > 255 or minor > 255 or patch > 65535 or build > 65535:
        raise ValueError(f"{version}, build {build}: too big for Windows")
    return {
        "npm": version,
        "pip": core + (f"rc{candidate}" if candidate else ""),
        "dpkg": core + (f"~rc.{candidate}" if candidate else ""),
        "windows file": f"{core}.{build}",
        "windows installer": core,
    }


def four_numbers(a: str, b: str) -> int:
    """How Windows compares file versions: four numbers, most significant first."""
    left, right = (tuple(map(int, version.split("."))) for version in (a, b))
    return (left > right) - (left < right)


if __name__ == "__main__":
    made = [("2.9.0", 811), ("2.10.0-rc.1", 830), ("2.10.0-rc.2", 834), ("2.10.0-rc.10", 861), ("2.10.0", 862)]
    forms = [spellings(*release) for release in made]
    for name, value in forms[1].items():
        print(f"{name:18} {value}")
    for name, compare in {"npm": npm, "pip": pip, "dpkg": dpkg, "windows file": four_numbers}.items():
        in_order = all(compare(a[name], b[name]) < 0 for a, b in zip(forms, forms[1:]))
        print(f"{name:18} {'keeps the release order' if in_order else 'WRONG ORDER'}")
    for bad in ("2026.12.1", "2.04.1", "2.10.0-rc.01", "2.4.2-dev.17", "2.10", "2.4.1.0", "2.10.0-rc."):
        try:
            print(f"{bad:18} ACCEPTED {spellings(bad, 1)}")
        except ValueError as problem:
            print(f"{bad:18} refused: {problem}")
