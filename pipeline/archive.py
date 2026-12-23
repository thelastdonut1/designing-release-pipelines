"""Step 11, archive: copies the evidence to where nobody can change or delete it.

Takes in:       every file of this attempt, the test report too, what each step said
                (progress.json), the public key, and the index.
Leaves behind:  copies under evidence/<version>/<build>/, and the index in evidence/index/.
Run again:      like upload: the same bytes are fine.

By the time somebody asks what was tested before 2.4.1 went out, the folder that this ran
in will be gone, and so will the logs of any CI system.
"""
from pipeline.bucket import INDEX
from pipeline.common import git
from pipeline.sign import PUBLIC


def keep_index(bucket) -> None:
    """Keep the index as it is now, under its own hash. Its moves say what moved when."""
    _, etag, body = bucket.request("GET", INDEX)
    bucket.create(f"evidence/index/{etag}.json", body)


def perform(run) -> str:
    place = f"evidence/{run.version}/{run.build}/"
    paths = [*run.files.iterdir(), run.memory]
    evidence = {path.name: path.read_bytes() for path in paths}
    evidence[PUBLIC] = git(run.repo, "cat-file", "blob", f"{run.commit}:{PUBLIC}")
    for name, data in sorted(evidence.items()):
        run.bucket.create(place + name, data)
    keep_index(run.bucket)
    return f"{len(evidence)} files in {place}, for good"
