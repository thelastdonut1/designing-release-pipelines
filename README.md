# Designing Release Pipelines: the code

The programs from the book *Designing Release Pipelines: How software gets from a commit to a machine you don't control*.
One folder per chapter. They are short, they make their own temporary files, and most of them need nothing but
Python 3.11 or later.

Run one program from its own folder:

    cd ch01
    python half_release.py

Run a whole chapter, each program in a clean copy of the folder:

    python run_chapter.py ch01

A few programs use a library. To have them all:

    python -m pip install -r requirements.txt

The workflow in `.github/workflows/labs.yml` runs every chapter on Windows, macOS and Linux.

These programs explain ideas. They are not meant for production use, and some of them do unsafe things on purpose, to
show what goes wrong.
