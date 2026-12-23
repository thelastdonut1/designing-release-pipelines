"""Which installed version does an upgrade replace? The rule of a real package, applied to three ways of numbering.

The upgrade rows of an ordinary .msi look for products below its own version, to remove them, and above it, to
refuse. Neither bound includes the version itself. The engine compares three numbers and ignores a fourth.
This program applies those documented rules. It doesn't run Windows Installer.
"""
STAGES = {"alpha": 0xA, "beta": 0xB, "rc": 0xC, "final": 0xF}


def cut_at_hyphen(patch, stage, count):
    return (2, 5, patch)


def fourth_number(patch, stage, count):
    return (2, 5, patch, STAGES[stage] * 16 + count)


def packed(patch, stage, count):
    """As CPython numbers its own Windows package: PC/layout/support/constants.py, VER_FIELD3."""
    return (2, 5, patch * 256 + STAGES[stage] * 16 + count)


def what_happens(installed, arriving):
    old, new = installed[:3], arriving[:3]                 # a fourth number is ignored
    return "replaced" if old < new else "refused" if old > new else "both stay installed"


if __name__ == "__main__":
    show = lambda version: ".".join(map(str, version))
    print(f"{'':24}{'2.5.0-rc.1':14}{'2.5.0':14}when 2.5.0 arrives")
    for name, scheme in (("cut at the hyphen", cut_at_hyphen), ("stage in the fourth", fourth_number),
                         ("stage in the third", packed)):
        candidate, final = scheme(0, "rc", 1), scheme(0, "final", 0)
        print(f"{name:24}{show(candidate):14}{show(final):14}{what_happens(candidate, final)}")
    order = [packed(*v) for v in ((0, "alpha", 1), (0, "beta", 1), (0, "rc", 1), (0, "rc", 2), (0, "final", 0),
                                  (1, "rc", 1), (1, "final", 0))]
    assert order == sorted(set(order)) and packed(255, "final", 0)[2] <= 65535 < packed(256, "alpha", 0)[2]
