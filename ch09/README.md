# Chapter 9. Signatures

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**At the start of the chapter**

- `one_time.py`: a complete signature scheme, standard library only.
- `try_one_time.py`: uses it, attacks it, then swaps the key as well.
- `show_one_time.py`: five of its 256 pairs, with real numbers.
- `ed25519_demo.py`: the same promise from a production scheme. Needs `cryptography`.

**Certificates: somebody vouches for the key**

- `show_certificate.py`: what a certificate says, read out of a signed program. Needs the same.

**What Windows hashes**

- `authenticode.py`: what a Windows signature covers, checked by hand on a real program. Needs `cryptography`, `asn1crypto` and a signed .exe.
- `authenticode_changes.py`: which changes does the Windows hash notice? Needs the same.
- `appended_data.py`: is data after a program's last section part of the Windows hash? Needs the same libraries and a signed installer.

**Why a timestamp outlives the certificate**

- `tiny_certificates.py`: certificates, timestamps and revocation with nothing hidden. Needs `cryptography`.
- `try_certificates.py`: expiry, theft, revocation and the wrong signer. Needs `cryptography`.

**macOS asks Apple as well**

- `macos_pages.py`: recomputes the page hashes of a macOS signature. Needs the same libraries and a signed macOS program.

**Sign the claim, not the file**

- `renamed.py`: signs an old installer, renames it, verifies it again. Needs minisign.
- `signed_list.py`: one signature for a whole release. Needs minisign 2.0.1.
- `list_by_hand.py`: the same, typed the way a person would type it. Needs minisign; Linux and macOS.
- `stamp_list.py`: a timestamp authority made up on the spot. Needs the `openssl` program.
- `signed_tag.py`: signed Git tags, and what `verify-tag` doesn't compare. Needs Git and GnuPG.
- `npm_line.py`: npm signs one line of text per package version. Needs `cryptography`.
- `linux_packages.py`: does a Linux package carry its own signature? Give it an .rpm and a .deb.
- `package_index.py`: one signature, thousands of packages. Needs Ubuntu, the network and a folder called data.

**Signing without a key to keep**

- `npm_record.py`: opens one npm provenance record and checks every layer by hand. Needs `cryptography`.
- `npm_record_tampered.py`: damages the record in one place at a time. Needs `cryptography`.

**What the public log is for**

- `tiny_log.py`: a public log in miniature.

**Signed by whom**

- `who_signed.py`: the same valid records, judged with and without asking who signed them. Needs `sigstore`.
- `which_branch.py`: asks `gh` about a file that was built on a branch nobody had merged, one condition at a time. Needs GitHub CLI and get_data.py.

**Sign first, hash last**

- `larkspur.yml`: a signing pipeline for GitHub Actions, to read. It uses made-up actions and accounts.
- `signing_check/`: its two PowerShell steps, run against eleven cases: `pwsh -NoProfile -File signing_check/cases.ps1`. Needs PowerShell 7.

**When a key is lost, stolen or out of date**

- `two_keys.py`: what installed copies do when your signing key is lost or stolen. Needs `cryptography`.
- `spare_key.py`: once a year: does the spare key still work, and does the program believe it? Needs minisign.

**Set-up, and files that other programs use**

- `get_data.py`: fetches what the next four programs read. Needs the network and `sigstore`.

**Not in this folder**

- `data/unmerged/trusted_root.jsonl` and most of `data/` are made by `get_data.py`.

The commands with arguments, in an order that works, are in `run.json`.
