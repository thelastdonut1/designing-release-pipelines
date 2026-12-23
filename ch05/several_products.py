"""One repository, two products and a folder that both use. Which product needs a release?

Asks Git what changed since each product's own last tag. Usage: python several_products.py
"""
import subprocess, tempfile
from pathlib import Path

PRODUCTS = {"viewer": ["viewer", "shared"], "server": ["server", "shared"]}     # folders each is built from


def git(*arguments, check=True):
    return subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
                           "-c", "user.name=x", "-c", "user.email=x@example.com", *arguments],
                          check=check, capture_output=True, text=True)


def commit(name):
    Path(name).parent.mkdir(exist_ok=True)
    with open(name, "a", encoding="utf-8") as file:
        file.write("one more line\n")
    git("add", ".")
    git("commit", "-m", f"change {name}")


def last_tag(product):
    return git("describe", "--tags", "--abbrev=0", "--match", f"{product}/v*").stdout.strip()


def needs_release(product, folders=None, since=None):
    """git diff --quiet exits with 0 if nothing in these folders differs from the tagged commit, with 1 if
    something does, and with a higher number if it couldn't find out."""
    code = git("diff", "--quiet", since or last_tag(product), "HEAD", "--", *(folders or PRODUCTS[product]),
               check=False).returncode
    return {0: "nothing to do", 1: "release"}.get(code, f"can't tell (exit code {code})")


if __name__ == "__main__":
    import os
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        git("init", "-b", "main")
        for name in ("viewer/a", "server/a", "shared/a"):
            commit(name)
        git("tag", "viewer/v2.4.0")
        git("tag", "server/v1.9.0")
        for name in (None, "viewer/a", "shared/a"):
            if name:
                commit(name)
            print(f"{'after a change in ' + name.split('/')[0] if name else 'right after tagging':25}",
                  *(f"{p}: {needs_release(p):14}" for p in PRODUCTS))
        print("the server again, looking at its own folder only:",
              needs_release("server", ["server"]))
        print("compared with a tag that this copy doesn't have:", needs_release("viewer", since="viewer/v2.3.0"))
        os.chdir("/")
