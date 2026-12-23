"""CVSS 3.1 base score from the vector string, scope unchanged. Constants from the specification."""
import sys

W = {"AV": {"N": .85, "A": .62, "L": .55, "P": .2}, "AC": {"L": .77, "H": .44},
     "PR": {"N": .85, "L": .62, "H": .27}, "UI": {"N": .85, "R": .62},
     "C": {"H": .56, "L": .22, "N": 0}, "I": {"H": .56, "L": .22, "N": 0},
     "A": {"H": .56, "L": .22, "N": 0}}


def roundup(x):
    """Smallest number with one decimal that is not less than x (appendix A)."""
    n = round(x * 100000)
    return n / 100000 if n % 10000 == 0 else (n // 10000 + 1) / 10


def base_score(vector):
    m = dict(part.split(":") for part in vector.removeprefix("CVSS:3.1/").split("/"))
    assert m["S"] == "U", "changed scope uses other constants"
    v = {k: W[k][m[k]] for k in W}
    impact = 6.42 * (1 - (1 - v["C"]) * (1 - v["I"]) * (1 - v["A"]))
    exploitability = 8.22 * v["AV"] * v["AC"] * v["PR"] * v["UI"]
    return 0.0 if impact <= 0 else roundup(min(impact + exploitability, 10))


if __name__ == "__main__":
    for name, vector in [
            ("libwebp, as published", "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H"),
            ("in Larkspur 2.2.0    ", "CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H"),
            ("in Larkspur 2.4.1    ", "CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:N/I:N/A:N")]:
        print(f"{name}  {base_score(vector):4}  {vector}")
