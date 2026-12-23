# Chapter 9. Signatures

Programs that need more than Python 3.11 or later say so.

- `one_time.py`: a complete signature scheme, standard library only.
- `try_one_time.py`: uses it, attacks it, then swaps the key as well.
- `show_one_time.py`: five of its 256 pairs, with real numbers.
- `ed25519_demo.py`: the same promise from a production scheme. Needs `cryptography`.
- `tiny_certificates.py`: certificates, timestamps and revocation with nothing hidden. Needs `cryptography`.
- `try_certificates.py`: expiry, theft, revocation and the wrong signer. Needs `cryptography`.
- `two_keys.py`: what installed copies do when your signing key is lost or stolen. Needs `cryptography`.
- `authenticode.py`: what a Windows signature covers, checked by hand on a real program. Needs `cryptography`, `asn1crypto` and a signed .exe.
- `authenticode_changes.py`: which changes does the Windows hash notice? Needs the same.
- `show_certificate.py`: what a certificate says, read out of a signed program. Needs the same.
- `macos_pages.py`: recomputes the page hashes of a macOS signature. Needs the same libraries and a signed macOS program.
- `linux_packages.py`: does a Linux package carry its own signature? Give it an .rpm and a .deb.
- `package_index.py`: one signature, thousands of packages. Needs Ubuntu, the network and a folder called data.
- `get_data.py`: fetches what the next four programs read. Needs the network and `sigstore`.
- `npm_line.py`: npm signs one line of text per package version. Needs `cryptography`.
- `npm_record.py`: opens one npm provenance record and checks every layer by hand. Needs `cryptography`.
- `npm_record_tampered.py`: damages the record in one place at a time. Needs `cryptography`.
- `who_signed.py`: the same valid records, judged with and without asking who signed them. Needs `sigstore`.
- `tiny_log.py`: a public log in miniature.
- `signed_tag.py`: signed Git tags, and what `verify-tag` doesn't compare. Needs Git and GnuPG.
- `renamed.py`: signs an old installer, renames it, verifies it again. Needs minisign.
- `signed_list.py`: one signature for a whole release. Needs minisign 2.0.1.
- `stamp_list.py`: a timestamp authority made up on the spot. Needs the `openssl` program.
- `larkspur.yml`: a signing pipeline for GitHub Actions, to read. It uses made-up actions and accounts.
- `signing_check/`: its last check, run against eight cases: `pwsh -NoProfile -File signing_check/cases.ps1`. Needs PowerShell 7.

The commands with arguments, in an order that works, are in `run.json`.
