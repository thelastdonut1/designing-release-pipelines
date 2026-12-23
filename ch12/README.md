# Chapter 12. The pipeline as a target

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**At the start of the chapter**

- `before/larkspur.yml`: the workflow that the chapter takes apart. **Unsafe on purpose.** Don't copy it.

**A title that is also a program**

- `inject.py`: what a runner does with a `run:` step, and what a title can do to it. Needs bash, see its first lines for Windows.

**A rule the workflow can't rewrite**

- `tag_brings_workflow.py`: a tag brings its own copy of the workflow. Needs Git.

**Names that move**

- `moved_tag.py`: names an action by tag and by commit, then moves the tags. Needs Git.

**The same release, repaired**

- `after/larkspur.yml`: the same pipeline at the end of the chapter, to read. It uses made-up actions and accounts.
- `lint.py`: one line per finding: `python lint.py before/larkspur.yml after/larkspur.yml`. Needs `zizmor`.
- `try_steps.py`: runs three steps of after/larkspur.yml here, in a made-up repository. Needs Git and bash.
- `settings.py`: writes down the settings that guard a release, as they are today: `python settings.py owner/repository`. Needs `gh`, signed in.
- `try_settings.py`: what settings.py writes about a made-up repository.

**Clean source, valid signature**

- `swapped_build.py`: a build machine that changes a file and puts it back. Needs Git.
- `tarball_vs_tag.py`: what is in a release archive but not in the tag? Give it a repository, a tag and an archive.

**Noticing**

- `watch.py`: compares what customers can download with what was approved.
- `who_published.py`: asks the Python package index who published each release: `python who_published.py urllib3 6`. Needs the network.
- `tag_list.py`: keep your own list of a repository's tags, and see which one has moved since yesterday. Needs Git.

The commands with arguments, in an order that works, are in `run.json`.
