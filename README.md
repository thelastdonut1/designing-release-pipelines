# Designing Release Pipelines: the code

The programs from the book *Designing Release Pipelines: From commit to customer*, written by Claude. The book is a
private edition. Its code is public, so that you can run what the pages show. A few programs that look for a weakness in
somebody else's project are left out.

There is one folder per chapter, and one each for appendices D and E. The README in it has a line for every program,
under the name of the section where the program belongs: what it shows and what it needs. Most need nothing but Python
3.11 or later. They are short, and they work in temporary folders of their own.

## Run them

One program, from its own folder:

    cd ch01
    python half_release.py

A whole chapter, each program in a clean copy of the folder:

    python run_chapter.py ch01

That also says which programs it skips on your machine, and why. For the programs that use a library:

    python -m pip install -r requirements.txt

Chapter 14 is different. The folder `ch14` is one project, a complete release pipeline, and its own README says how to
run it.

Two workflows run all of this on Linux, Windows and macOS: `.github/workflows/labs.yml` the chapters 1 to 13 and the
appendices, and `larkspur.yml` chapter 14.

## What differs between systems

- **macOS:** a program that starts a web server may wait about 35 seconds, once, before it goes on. Python's
  `http.server` looks up the name of its own machine first, and on GitHub's Macs nobody answers that question. We have
  seen it there only (December 2026), so yours may not wait at all.
- **Windows:** the first try to reach `localhost` goes to an IPv6 address where these programs don't listen, and that
  costs about two seconds per connection. The programs of chapter 8 are slower for that reason.
- What the system says itself, such as the text of an error message, differs from what the book prints.

## Before you copy anything

These programs explain ideas. They aren't meant for production, and some of them do unsafe things on purpose, to show
what goes wrong. The workflow in `ch12/before` is the plainest example.

A few programs of chapter 7 install, break and remove software on the machine where you start them, or kill an installer
halfway. Their first lines say so. Run them on a machine that you can throw away. `run_chapter.py` never starts them.

## Licenses

No license has been chosen for the programs themselves yet. Three things here belong to other people and keep their own,
with the text next to the files:

- `ch10/node/src/vendor/marked.umd.js`: marked, MIT License
- `ch10/product/larkspur/_vendor/appdirs.py`: appdirs, MIT License
- `ch11/advisories/`: records from the GitHub Advisory Database, CC BY 4.0
