# For one run, put these lines into the release job as a last step. All three should end in AccessDenied.
# If one of them works, the role can do too much. The third command in setup.sh puts the rule back.
echo test > test.txt
aws s3api put-object --bucket larkspur-releases --key releases/test.txt --body test.txt || true
aws s3api delete-object --bucket larkspur-releases --key "releases/$VERSION/SHA256SUMS" || true
aws s3api delete-bucket-policy --bucket larkspur-releases || true
