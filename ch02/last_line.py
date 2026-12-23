"""How often is the last line of a tag list the newest release?

    git ls-remote --tags https://github.com/cli/cli > tags.txt
    python last_line.py tags.txt

Replays the releases in the order of their numbers. After each one it sorts the tags as text, the way the
server's list and plain "git tag" are sorted, and looks at the last line. Tags like v2.10.0 only.
"""
import re, sys
from pathlib import Path


def written_by_a_shell(file: str) -> str:
    """Text from a file made with ">". That is UTF-8, except in Windows PowerShell 5, which writes UTF-16."""
    data = Path(file).read_bytes()
    return data.decode("utf-16" if data[:2] == b"\xff\xfe" else "utf-8")


found = re.findall(r"refs/tags/(v(\d+)\.(\d+)\.(\d+))$", written_by_a_shell(sys.argv[1]), re.M)
releases = [tag for tag, *_ in sorted(found, key=lambda row: tuple(map(int, row[1:])))]

stretches = []                                             # [right or wrong, first, last, answer, how many]
for n, newest in enumerate(releases, 1):
    answer = max(releases[:n])                             # the last line of a text sort
    right = answer == newest
    if stretches and stretches[-1][0] == right:
        stretches[-1][2:] = [newest, answer, stretches[-1][4] + 1]
    else:
        stretches.append([right, newest, newest, answer, 1])

for right, first, last, answer, count in stretches:
    verdict = "right" if right else f"wrong, the last line says {answer}"
    print(f"{first:>9} to {last:9} {count:4} releases  {verdict}")
print(sum(s[4] for s in stretches if s[0]), "right out of", len(releases))
