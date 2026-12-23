# Checking the signing jobs without a signing account

`list.ps1` and `check.ps1` are the two PowerShell steps of the job `sign-program` in `../larkspur.yml`. `take_out.py` takes them out
unchanged, plus the error setting that GitHub adds for `shell: pwsh`. `cases.ps1` runs both against eleven folders, with a stand-in
for `Get-AuthenticodeSignature`, because the real cmdlet exists only on Windows. So this tests the scripts' decisions, not a signature.

    pwsh -NoProfile -File cases.ps1

Run on December 23, 2026 with PowerShell 7.7.1 on Linux.

On the same day both scripts ran on GitHub's machines with Windows Server 2022, Windows Server 2025 and Windows 11 (PowerShell 7.6.11,
SignTool 10.0.26100.9457), with the real cmdlet, real signatures from a test root that was made there, timestamps from Microsoft's
server, and a library of Python's that carries its maker's signature. All eleven cases gave the same answers.

The last case is about names. PowerShell reads `lib[1].dll` as a pattern, so the first version of the scripts, without `-LiteralPath`,
looked at `lib1.dll` instead and accepted an unsigned library.

One thing the check doesn't see: Windows also calls a file `Valid` when its hash is in a catalog that Windows itself brings. Such a
file is a copy of one of Windows' own, unchanged, and it isn't on the list of files that nobody has signed.

The jobs themselves have never run: that needs a signing account. `../larkspur.yml` is Chapter 12's `after/larkspur.yml` with three jobs
in the place of `sign`. zizmor 1.33.1 has nothing to report (nine suppressed notes about job names and concurrency), and actionlint 1.7.12
doesn't know two of its keys, `cache-mode` and `queue`, and one label, `ubuntu-26.04`.
