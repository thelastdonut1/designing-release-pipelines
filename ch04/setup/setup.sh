aws s3api create-bucket --bucket larkspur-releases --object-lock-enabled-for-bucket
aws s3api put-object-lock-configuration --cli-input-json file://lock.json
aws s3api delete-public-access-block --bucket larkspur-releases
aws s3api put-bucket-policy --bucket larkspur-releases --policy file://policy.json
aws s3api create-bucket --bucket larkspur-internal
aws s3api put-bucket-lifecycle-configuration --cli-input-json file://expiry.json
