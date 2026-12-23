#!/bin/bash
# Build a small macOS installer package, read what it would install, install it, upgrade it, break it, and see what is left.
# Needs an administrator, on a machine that you are going to throw away.
lab=$(mktemp -d) && cd "$lab" || exit 1
id=com.example.larkspur; home=/usr/local/larkspur
state() { echo "program: $($home/larkspur 2>/dev/null || echo none); files: $(ls $home 2>/dev/null | tr '\n' ' '); receipt: $(pkgutil --pkg-info $id 2>/dev/null | awk '/^version/ {print $2}' | grep . || echo none)"; }
build() {    # version, extra options of pkgbuild; packs what is in the folder root
  printf '#!/bin/sh\necho "larkspur %s"\n' "$1" > root$home/larkspur; chmod 755 root$home/larkspur
  pkgbuild --quiet --root root --identifier $id --version "$1" --install-location / "${@:2}" "larkspur-$1.pkg"
}
install() { sudo installer -pkg "larkspur-$1.pkg" -target / >said.txt 2>&1; echo "installer -pkg larkspur-$1.pkg: exit code $?, $(tail -1 said.txt)"; state; }

mkdir -p root$home scripts
echo "theme=light" > root$home/settings.ini; echo "only in 2.4.0" > root$home/legacy.txt
build 2.4.0
echo "## Reading a package before installing it"
pkgutil --check-signature larkspur-2.4.0.pkg | sed -n '2p'
echo "spctl: $(spctl --assess --type install -vv larkspur-2.4.0.pkg 2>&1 | tr '\n' ' ')"
echo "what it would install:"; pkgutil --payload-files larkspur-2.4.0.pkg | sed 's/^/   /'
pkgutil --expand larkspur-2.4.0.pkg opened && echo "what is inside: $(ls opened | tr '\n' ' ')"

echo; echo "## Install, upgrade to a version without legacy.txt, go back"
install 2.4.0
sudo sh -c "echo 'theme=dark, changed by the customer' > $home/settings.ini"
rm root$home/legacy.txt; build 2.4.1; install 2.4.1
echo "settings after the upgrade: $(cat $home/settings.ini)"
install 2.4.0

echo; echo "## A package whose first script fails, then one whose last script fails"
printf '#!/bin/sh\nexit 1\n' > scripts/preinstall; chmod 755 scripts/preinstall
build 2.4.2 --scripts scripts; install 2.4.2
mv scripts/preinstall scripts/postinstall
build 2.4.3 --scripts scripts; install 2.4.3
printf '#!/bin/sh\nexit 0\n' > scripts/postinstall
build 2.4.3 --scripts scripts; echo "the cause is fixed, and it runs again"; install 2.4.3

echo; echo "## Removing it"
echo "files that the receipt names: $(pkgutil --files $id | tr '\n' ' ')"
sudo pkgutil --forget $id; state
sudo rm -rf $home
