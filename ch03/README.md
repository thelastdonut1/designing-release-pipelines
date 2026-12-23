# Chapter 3. Builds

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**Four leaks, closed one at a time**

- `larkspur/`: the made-up C program that most of these programs build. `build.py` can close each of its four leaks.
- `two_builds.py`: one commit, two people, a second apart: builds it twice and closes one leak at a time. Needs gcc, or another compiler with `--cc`.
- `pack.py`: chapter 1's zip function, and the same function with the machine taken out of it.
- `toolchains.py`: one tiny program, built twice by every toolchain that is installed. Skips the others.
- `repeatable.py`: runs a build command so that the clock, Python's random hashes and the PATH can't change the result.
- `named.py`: what a build puts into a package without being asked. Needs npm and the network.

**What the differences were hiding**

- `noise.py`: can you see a real change among accidental ones? Needs gcc.

**What a new machine brings along**

- `forgotten.py`: a dependency that is on nobody's list passes every test at home. Linux, gcc and binutils.
- `needs.py`: what a Linux program asks of the machine it runs on. Needs binutils.

**The other computer in the build**

- `ways.py`: what three ways of building ask of the customer's C library. Linux, gcc, binutils and Go.
- `abi.py`: a library and a customer who don't agree about one setting of GCC's C++ library. Needs g++.
- `deploy.py`: hands a library to somebody who doesn't use your package manager. Needs Conan.

**Pinned by name, pinned by content**

- `pinned.py`: pinned by name, pinned by content. Uses pip, without a network.

**A cache is an input that nobody wrote down**

- `cache_history.py`: one commit, one cache key, two different programs. Needs Conan and a C compiler called `cc`.

**What the last differences cost**

- `training.py`: a compiler that watches the program run makes a program that depends on what it saw. Linux and gcc.

**How far to go**

- `build_twice.py`: builds anything twice under different conditions and says what leaked. Give it a folder, an output and a command.
- `windows_build.yml`: the least that a release build of a Python program for Windows needs, as a workflow to copy.

**What else comes out of a build**

- `inputs.py`: writes down what a build used, or "unknown". Give it a source folder and an output.
- `inputs_demo.py`: commits Larkspur, builds it and runs inputs.py on it. Needs Git and gcc.
- `symbols.py`: a crash address only makes sense next to the debug information of the same build. Linux, gcc, clang and binutils.

The commands with arguments, in an order that works, are in `run.json`.
