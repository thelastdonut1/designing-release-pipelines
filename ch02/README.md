# Chapter 2. Names, versions and hashes

Programs that need more than Python 3.11 or later say so.

- `packages.py`: looks inside zip, tar, .deb and .rpm files without installing them; other programs here use it.
- `agree.sh`: stops a build when the tag and the source name different versions. Needs a POSIX shell.
- `no_tags.py`: `git describe` on four copies of one commit, as a laptop and three build machines have it. Needs Git.
- `moved_tag.py`: two people, one tag name, two commits, and what a push of a tag refuses. Needs Git.
- `three_orders.py`: when should the tag appear? Three orders and three accidents. Needs Git.
- `which_is_newest.py`: gives the same versions to eight tools and shows the order they come back in. Skips what isn't installed. Uses `npm install semver` and `packaging`.
- `fits.py`: where does a version string fit? Needs Node with `npm install semver`, `packaging` and dpkg.
- `spell.py`: one version, written the way each reader needs it. Needs the same as fits.py.
- `exe_version.py`: reads the version record inside a Windows program, on any system. Give it a program.
- `two_promises.py`: callers that still compile are not callers that still run. Needs a C compiler called `cc`.
- `write_version.py`: writes down what is about to be built, and refuses to guess. Needs Git.
- `write_version_demo.py`: three builds with it, two of them refused. Needs Git.
- `stamp.py`: what Go writes into a program by itself, in four situations. Needs Git and Go.
- `release_record.py`: records every file of a release, and says later where a stray file came from. Give it files.
- `three_boxes.py`: one program in three packages: compares the hashes inside. Give it the packages.
- `two_products.py`: `git describe` in a repository that holds two products. Needs Git and a copy of a repository, see its first lines.
- `archive_twice.py`: one tag, two archives, the same files. Needs Git 2.38 or later, gzip and a repository.
- `short_ids.py`: two commits that share a short ID, and what Git says about it. Needs Git.
- `twin.go`: makes a commit whose ID starts like another one's: `go run twin.go 7`. Needs Go and Git.
