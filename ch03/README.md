# Chapter 3. Builds

Programs that need more than Python 3.11 or later say so.

- `larkspur/`: the made-up C program that most of these programs build. `build.py` can close each of its four leaks.
- `two_builds.py`: one commit, two people, a second apart: builds it twice and closes one leak at a time. Needs gcc, or another compiler with `--cc`.
- `noise.py`: can you see a real change among accidental ones? Needs gcc.
- `toolchains.py`: one tiny program, built twice by every toolchain that is installed. Skips the others.
- `pack.py`: chapter 1's zip function, and the same function with the machine taken out of it.
- `build_twice.py`: builds anything twice under different conditions and says what leaked. Give it a folder and a command.
- `named.py`: what a build puts into a package without being asked. Needs npm and the network.
- `forgotten.py`: a dependency that is on nobody's list passes every test at home. Linux, gcc and binutils.
- `needs.py`: what a Linux program asks of the machine it runs on. Needs binutils.
- `ways.py`: what three ways of building ask of the customer's C library. Linux, gcc, binutils and Go.
- `abi.py`: a library and a customer who don't agree about one setting of GCC's C++ library. Needs g++.
- `deploy.py`: hands a library to somebody who doesn't use your package manager. Needs Conan.
- `pinned.py`: pinned by name, pinned by content. Uses pip, without a network.
- `cache_history.py`: one commit, one cache key, two different programs. Needs Conan and a C compiler called `cc`.
- `training.py`: a compiler that watches the program run makes a program that depends on what it saw. Linux and gcc.
- `inputs.py`: writes down what a build used, or "unknown". Give it a source folder and an output.
- `inputs_demo.py`: commits Larkspur, builds it and runs inputs.py on it. Needs Git and gcc.
- `symbols.py`: a crash address only makes sense next to the debug information of the same build. Linux, gcc, clang and binutils.

The commands with arguments, in an order that works, are in `run.json`.
