# Chapter 5. Publishing as a transaction

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**At the start of the chapter**

- `loop.py`: the simplest publisher there is: copy the new files over the old ones.

**Half a release, on the record**

- `pypi_window.py`: how long was a release on PyPI only half there? `python pypi_window.py name==version`. Needs the network.
- `pip_window.py`: what pip does with a release that is half there. Uses pip, without a network.

**One write that counts**

- `orders.py`: three ways to publish six files, stopped at every possible point.
- `half_copied.py`: can a customer read a file while it is being copied?
- `stand_in.py`: a stand-in for the part of GitHub's API that publishes releases. It can misbehave on request.

**The switch can't count**

- `package_contents.py`: what is inside the new package that wasn't inside the last one? Give it two packages or folders.
- `count.py`, `expected.txt`: are exactly the expected files here? `python count.py 2.4.1 dist`.

**Look, then act**

- `publish.py`: a publisher that can be interrupted anywhere and simply run again.
- `until_cases.py`: does the loop inside publish.py end in the right place, whatever the server says?
- `starting_points.py`: starts publish.py from different points and shows where it ends. `--more` adds the points that the book doesn't print.
- `fault_matrix.py`: hits every write of a release with every kind of trouble. Takes a minute or two.
- `append_loop.py`: adds a line to a list in a bucket and loses one reply, twice.

**What you can take back**

- `limits.py`: tools that delete or move pointers, with a limit on each.

**Several places, no common switch**

- `destinations.py`: one release, several destinations: in which order?
- `finer_steps.py`: the same question with every upload counted as a step of its own.
- `apt_repository.py`: publishes to a small repository for apt, one write at a time, and lets the real apt look after each. Needs apt-get, dpkg-deb and gpg.
- `dnf_repository.py`: the same for dnf. Needs dnf, createrepo_c and gpg, and two versions of a package.
- `several_products.py`: one repository, two products: which of them needs a release? Needs Git.

**Stopped halfway**

- `release.yml`: a whole release as a workflow to copy: count, try, publish, look from outside.
- `rehearse.py`: runs the commands of release.yml on your machine, without GitHub. Linux and `pyyaml`.

**Look again from outside**

- `outside.py`: looks at a published release the way a customer does. Give it an address and a list of hashes.
- `unreleased.py`: do the newest version tags have files that a stranger can fetch? Give it a repository and the name of a file.

**Five questions for any pipeline**

- `dealers.py`: the same method for a program that is sold through dealers.

**Set-up, and files that other programs use**

- `clients.py`: makes a folder with the files of a release.

The commands with arguments, in an order that works, are in `run.json`.
