# Chapter 5. Publishing as a transaction

Programs that need more than Python 3.11 or later say so.

- `loop.py`: the simplest publisher there is: copy the new files over the old ones.
- `half_copied.py`: can a customer read a file while it is being copied?.
- `orders.py`: three ways to publish six files, stopped at every possible point.
- `pip_window.py`: what pip does with a release that is half there. Uses pip, without a network.
- `package_contents.py`: what is inside the new package that wasn't inside the last one? Give it two packages.
- `publish.py`: a publisher that can be interrupted anywhere and simply run again.
- `stand_in.py`: a stand-in for the part of GitHub's API that publishes releases. It can misbehave on request.
- `clients.py`: makes a folder with the files of a release.
- `starting_points.py`: starts publish.py from six different points and shows where it ends.
- `fault_matrix.py`: hits every write of a release with every kind of trouble. Takes a minute or two.
- `append_loop.py`: adds a line to a list in a bucket and loses one reply. Needs `awscli`.
- `limits.py`: tools that delete or move pointers, with a limit on each.
- `destinations.py`: one release, several destinations: in which order?.
- `several_products.py`: one repository, two products: which of them needs a release? Needs Git.
- `outside.py`: looks at a published release the way a customer does. Give it an address and a list of hashes.
- `dealers.py`: the same method for a program that is sold through dealers.
