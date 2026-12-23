# Chapter 7. Installers and packages

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**Half an upgrade**

- `half_an_upgrade.py`: stops the simplest installer of installers.py after each change and starts the program.

**Check before you touch anything**

- `preflight.py`: every reason not to install, collected before anything is changed.

**An undo log**

- `installers.py`: three small installers that can be killed at any step: in place, with an undo log, side by side.
- `kill_every_step.py`: kills each installer at every step and looks at what it leaves behind.
- `kill_recovery.py`: kills the recovery as well, and then kills at random moments.
- `forgotten_step.py`: the fault that a kill at every step didn't find.

**Three ways to survive an interruption**

- `three_ways.py`: the three installers next to each other.

**The package is a database**

- `msi_tables.py`: reads the tables of a Windows Installer package, on any system. Give it an .msi.
- `windows/try_installer.py`: installs, repairs, upgrades, breaks and removes a made-up product with the real Windows Installer. As an administrator, on a machine that you are going to throw away.
- `windows/larkspur.py`, `windows/msi.py`: that made-up product, and a writer of .msi packages without a packaging tool. The programs in windows/ use them.

**The hole in the transaction**

- `custom_action.py`: an installer step that the undo log knows nothing about.

**An upgrade is an uninstall**

- `same_version.py`: which installed version does an upgrade replace? Three ways of numbering a candidate.

**Files in use**

- `windows/running_program.py`: what Windows lets you do to a program's file while the program is running.

**One command, a thousand machines**

- `windows/system_account.py`: an installer started as the system account, the way an administrator's tools do it. On a machine that you are going to throw away.
- `windows/from_powershell.ps1`: does a PowerShell script see msiexec's exit code? Give it one package that installs and one that fails.

**If your installer is an `.exe`**

- `larkspur.iss`: an Inno Setup script that keeps the old version whole until the new one is complete.
- `larkspur.nsi`: an NSIS script that exchanges the whole folder in two renames, or changes nothing.
- `setup_exe/plain.iss`: the installer as most people would write it, and what stays behind.
- `kill_installer.py`: is your own Windows installer safe to interrupt? It kills one at many moments of an upgrade. Only on a machine that you can throw away.

**Linux packages: undo up to a line, then resume**

- `deb_walk.py`: watches dpkg install, upgrade, fail, resume, remove and purge a tiny package. Needs dpkg; not as root.
- `rpm_walk.py`: watches rpm install, upgrade twice and remove a tiny package. Needs rpm and rpmbuild.

**The library that isn't there**

- `imports.py`: lists the libraries that a Windows program asks for when it starts. Give it a program or a wheel.
- `inside_pyinstaller.py`: lists what PyInstaller packed into a program of your own, without running it.

**A catalog entry for your installer**

- `cut_script.py`: `curl | sh`, with the connection cut at every byte. Needs a POSIX shell.
- `windows/winget.ps1`: checks a winget manifest for a made-up package and installs from it. Sends nothing to any catalog. Windows, on a machine that you can lose.

**Choosing a format**

- `macos/package.sh`: builds a small macOS package, installs it, upgrades it, breaks it, and shows what is left. As an administrator, on a machine that you are going to throw away.

**Testing an installer**

- `gate.py`: tries a finished installer on a machine that has never seen it, and lists every reason not to publish it. Made to be copied; windows/gate_msi.py, setup_exe/gate_larkspur.py and gate_deb.py use it. `python gate.py watch 600` prints what the machine changes by itself.
- `gate_deb.py`: puts five .deb packages through the gate, one of them fit to publish. Needs dpkg; not as root.
- `windows/gate_msi.py`: puts .msi packages through it. Windows, as an administrator, on a machine that you can lose.
- `setup_exe/gate_larkspur.py`, `setup_exe/larkspur.py`: puts a setup.exe through it: a Python program, packed with PyInstaller, in an Inno Setup installer. Windows, on a machine that you can lose.
- `upgrade_matrix.py`: upgrades from every old version, with two kinds of delete list.
