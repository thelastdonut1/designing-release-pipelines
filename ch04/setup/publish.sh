# Runs in the release job, with the finished files in dist/ and the version in VERSION. bash -e publish.sh
ls -- dist/* # an empty folder stops the job here
for file in dist/*; do
  aws s3api put-object --bucket larkspur-releases --if-none-match "*" \
    --key "releases/$VERSION/${file##*/}" --body "$file" || true
done
aws s3 cp "s3://larkspur-releases/releases/$VERSION/" stored/ --recursive
diff -r dist stored
