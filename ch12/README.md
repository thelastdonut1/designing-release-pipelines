# Chapter 12. The pipeline as a target

Programs that need more than Python 3.11 or later say so.

- `before/larkspur.yml`: the workflow that the chapter takes apart. **Unsafe on purpose.** Don't copy it.
- `after/larkspur.yml`: the same pipeline at the end of the chapter, to read. It uses made-up actions and accounts.
- `inject.py`: what a runner does with a `run:` step, and what a title can do to it. Needs bash, see its first lines for Windows.
- `lint.py`: one line per finding: `python lint.py before/larkspur.yml after/larkspur.yml`. Needs `zizmor`.
- `moved_tag.py`: names an action by tag and by commit, then moves the tags. Needs Git.
- `tag_brings_workflow.py`: a tag brings its own copy of the workflow. Needs Git.
- `swapped_build.py`: a build machine that changes a file and puts it back. Needs Git.
- `tarball_vs_tag.py`: what is in a release archive but not in the tag? Give it a repository, a tag and an archive.
- `who_published.py`: asks the Python package index who published each release: `python who_published.py urllib3 6`. Needs the network.
- `watch.py`: compares what customers can download with what was approved.

The commands with arguments, in an order that works, are in `run.json`.
