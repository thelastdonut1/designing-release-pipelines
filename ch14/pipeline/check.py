"""Step 1, check: may this commit become this version?

Takes in:       the repository, and the index of what is published.
Leaves behind:  nothing. It agrees, or it stops the release.
Run again:      it always runs, also when a killed release goes on: a tag can move.
"""
import re

from pipeline.common import Stop, git, tagged_commit


def perform(run) -> str:
    # The pipeline itself runs from this folder, so the folder must be what the tag means.
    if git(run.repo, "status", "--porcelain", "--untracked-files=normal"):
        raise Stop("some files here are not committed. Commit them or remove them")
    head = git(run.repo, "rev-parse", "HEAD").decode().strip()
    tagged = tagged_commit(run.repo, run.version)
    if head != tagged:
        raise Stop(f"v{run.version} is {tagged[:12]}, but {head[:12]} is checked out")
    if run.commit != tagged:
        raise Stop(f"this release began at {run.commit[:12]}, and v{run.version} is now "
                   f"{tagged[:12]}. Delete {run.memory.parent} to begin again")

    file = f"{tagged}:larkspur/src/larkspur/__init__.py"
    source = git(run.repo, "cat-file", "blob", file).decode()
    says = re.findall(r'^__version__ = "(.+?)"', source, re.M)
    if says != [run.version]:
        raise Stop(f"the tag says {run.version}, and the program says {says}")

    published = run.bucket.index()[0]["releases"].get(run.version)
    if published and published["prefix"] != run.prefix:
        raise Stop(f"{run.version} is taken by {published['prefix']}. Use a new number")
    return "the tag, the commit and the program agree, and no other build has the number"
