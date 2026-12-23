"""Which steps of a workflow run only when a tag is pushed?

    python dark_steps.py path/to/.github/workflows/build.yml

Those are the steps that nobody sees working between two releases. This reads the file as text, and knows
only one way of writing the condition: if: ... startsWith(github.ref, 'refs/tags/')
"""
import pathlib, re, sys


def steps(text):
    """(job, step, runs only for a tag?) for every named step"""
    job = None
    for block in re.split(r"(?m)^(?=  \w[\w-]*:\s*$|\s+- name: )", text.split("\njobs:", 1)[1]):
        if m := re.match(r"  (\w[\w-]*):\s*$", block.split("\n", 1)[0]):
            job = m[1]
        elif m := re.match(r"\s+- name: (.*)", block):
            condition = re.search(r"(?m)^\s+if: (.*)$", block)
            yield job, m[1], bool(condition and "refs/tags/" in condition[1])


if __name__ == "__main__":
    found = list(steps(pathlib.Path(sys.argv[1]).read_text()))
    for job in dict.fromkeys(j for j, _, _ in found):
        mine = [(name, dark) for j, name, dark in found if j == job]
        dark = [name for name, only_tags in mine if only_tags]
        print(f"{job}: {len(mine)} steps, {len(dark)} only for a tag")
        for name in dark:
            print("   ", name)
