"""What git describe says in a repository that holds two products.

    git clone --bare --filter=tree:0 https://github.com/moby/buildkit buildkit.git     (about 7 MB)
    python two_products.py buildkit.git 6cb726f20eda9d3afb13a33d62cad0175aba21d9

The commit is the head of BuildKit's main branch on December 22, 2026.
"""
import collections, re, subprocess, sys

repo, commit = sys.argv[1:3]


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout.strip()


tags = git("tag").split()
print(len(tags), "tags:", dict(collections.Counter(re.split(r"\d", tag)[0] for tag in tags)))
print("$ git describe")
print(git("describe", commit))
print("$ git describe --match 'v[0-9]*'")
print(git("describe", "--match", "v[0-9]*", commit))
