# The tag and the source must name the same version. Run it before building anything.
#     GITHUB_REF_NAME=v2.4.1 bash agree.sh        with version.txt in the current folder
asked="${GITHUB_REF_NAME#v}"
declared="$(head -n 1 version.txt)"
[ "$asked" = "$declared" ] || { echo "asked for $asked, source says $declared"; exit 1; }
