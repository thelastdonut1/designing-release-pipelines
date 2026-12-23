#!/bin/bash
# What a Mac says about a program that is unsigned, signed by nobody in particular, or changed, and about the mark that a
# browser leaves on a download. Needs Apple's command line tools. Works in a temporary folder.
lab=$(mktemp -d) && cd "$lab" || exit 1
echo "macOS $(sw_vers -productVersion) ($(sw_vers -buildVersion)), $(uname -m); Gatekeeper: $(spctl --status 2>&1)"

check() {    # what, expected, happened: compare with what was written down before the run
  if [ "$2" = "$3" ]; then echo "as expected $1: $3"; elif [ -z "$2" ]; then echo "no forecast $1: $3"
  else echo "SURPRISE    $1: $3   (expected $2)"; fi
}
start() {    # start a program for at most 25 seconds and print its exit code; 137 means killed, 142 means our time ran out
  perl -e 'alarm 25; exec @ARGV; exit 126' "$@" >said.txt 2>&1; echo $?
}
ask() {      # file, expected exit codes of: codesign, spctl, starting it
  codesign --verify --strict "$1" 2>codesign.txt; local signed=$?
  spctl --assess --type execute -vv "$1" 2>spctl.txt; local gate=$?
  check "$1: codesign, spctl, start" "$2" "$signed, $gate, $(start "./$1")"
  sed 's/^/              codesign: /' codesign.txt; sed 's/^/              spctl: /' spctl.txt; sed 's/^/              it says: /' said.txt
}

echo; echo "## Four copies of one program"
printf '#include <stdio.h>\nint main(void) { puts("larkspur 2.4.1"); return 0; }\n' > larkspur.c
cc -o linked larkspur.c
echo "as the linker made it: $(codesign -dv linked 2>&1 | grep -E 'flags|Signature' | tr '\n' ' ')"
cp linked unsigned && codesign --remove-signature unsigned
cp unsigned adhoc && codesign --sign - --identifier com.example.larkspur adhoc 2>/dev/null
cp adhoc changed && perl -0777 -pi -e 's/larkspur 2\.4\.1/larkspur 2.4.9/' changed
if [ "$(uname -m)" = arm64 ]; then ask unsigned "1, 3, 137"; else ask unsigned "1, 3, 0"; fi
ask adhoc "0, 3, 0"
if [ "$(uname -m)" = arm64 ]; then ask changed "1, 3, 137"; else ask changed "1, 3, "; fi

echo; echo "## The mark on a download"
python3 -m http.server 8123 --bind 127.0.0.1 >/dev/null 2>&1 & server=$!
sleep 2; mkdir got; (cd got && curl -sO http://127.0.0.1:8123/adhoc && chmod +x adhoc); kill $server
echo "extended attributes after curl: $(xattr got/adhoc | tr '\n' ' ')"
check "quarantine mark after curl" 0 "$(xattr got/adhoc | grep -c com.apple.quarantine)"
check "started from the shell, without the mark" 0 "$(start got/adhoc)"
cp got/adhoc marked
xattr -w com.apple.quarantine "0083;$(printf %x "$(date +%s)");Safari;$(uuidgen)" marked
echo "with a mark like a browser's: $(xattr -p com.apple.quarantine marked)"
ask marked ""
log show --last 2m --style compact --predicate 'process == "syspolicyd" OR subsystem == "com.apple.syspolicy"' 2>/dev/null \
  | grep -i -E "marked|gatekeeper|GK evaluateScan|Prompt|denied" | grep -v "DiskImage" | cut -c1-230 | tail -5

echo; echo "## An app, a ticket, and what can carry one"
mkdir -p Larkspur.app/Contents/MacOS && cp unsigned Larkspur.app/Contents/MacOS/Larkspur
cat > Larkspur.app/Contents/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>com.example.larkspur</string><key>CFBundleExecutable</key>
<string>Larkspur</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key>
<string>2.4.1</string></dict></plist>
PLIST
codesign --sign - Larkspur.app 2>/dev/null
echo "our app, signed ad hoc: $(spctl --assess --type execute -vv Larkspur.app 2>&1 | tr '\n' ' ')"
notarized="/Applications/Google Chrome.app"                                # any app from the web that is on this machine
[ -d "$notarized" ] && echo "an app from the web: $(spctl --assess --type execute -vv "$notarized" 2>&1 | sed 's/^.*\.app/app/' | tr '\n' ' ')"
[ -d "$notarized" ] && echo "its ticket: $(xcrun stapler validate "$notarized" 2>&1 | tail -1)"
ditto -c -k --keepParent Larkspur.app larkspur.zip
for file in larkspur.zip adhoc; do
  xcrun stapler staple "$file" >stapler.txt 2>&1; echo "stapling a ticket to $file: exit code $?, $(tail -1 stapler.txt | sed "s|$lab/||")"
done
