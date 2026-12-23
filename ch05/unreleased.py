"""Do the newest version tags have files that a stranger can fetch? For a job on a timer.

Usage: python unreleased.py REPOSITORY NAME [--tags N]
  REPOSITORY  https://github.com/OWNER/REPO
  NAME        a file that every release has, with {version} for the number: larkspur-{version}-SHA256SUMS
Looks at the N newest tags that read v1.2.3, five by default. Exits with 1 if one of them has no such file,
because its release never started, stopped halfway or is still a draft. (One that is being built this
minute shows up as well, so run it at an hour when nobody releases.)
"""
import argparse, http.client, re, subprocess, sys, urllib.request


def newest_tags(repository, count):
    listed = subprocess.run(["git", "ls-remote", "--tags", "--refs", repository, "v*"],
                            check=True, capture_output=True, text=True, timeout=60).stdout
    tags = re.findall(r"refs/tags/(v\d+\.\d+\.\d+)$", listed, re.MULTILINE)
    return sorted(tags, key=lambda tag: [int(n) for n in tag[1:].split(".")], reverse=True)[:count]


def answer(url):
    """What a stranger is told. Only the headers are asked for, not the file."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as reply:
            return reply.status
    except (OSError, http.client.HTTPException) as error:
        return getattr(error, "code", error)


if __name__ == "__main__":
    ask = argparse.ArgumentParser()
    ask.add_argument("repository")
    ask.add_argument("name")
    ask.add_argument("--tags", type=int, default=5)
    o = ask.parse_args()
    tags = newest_tags(o.repository, o.tags)
    wrong = not tags                        # no tags at all is a reason to look, too
    print("no tags like v1.2.3\n" * wrong, end="")
    for tag in tags:
        said = answer(f"{o.repository}/releases/download/{tag}/{o.name.replace('{version}', tag[1:])}")
        wrong = wrong or said != 200
        print(f"{tag:12} {'released' if said == 200 else f'NOTHING THERE: {said}'}")
    sys.exit(wrong)
