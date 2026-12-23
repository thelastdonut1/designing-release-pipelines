# Typed once, by the owner, who is signed in with "aws login". Put your own bucket names, region, account number
# and repository into the commands and into the files beside this one.
# A backslash at the end of a line says that the command goes on. PowerShell wants a backtick there.

# The store for releases: private, locked for ten years, each name under releases/ only once
aws s3api create-bucket --bucket larkspur-releases --object-lock-enabled-for-bucket \
  --region us-east-2 --create-bucket-configuration LocationConstraint=us-east-2
aws s3api put-object-lock-configuration --bucket larkspur-releases \
  --object-lock-configuration file://lock.json
aws s3api put-bucket-policy --bucket larkspur-releases --policy file://policy.json

# The role that the release job borrows. The first of the three is needed once in each Amazon account.
aws iam create-open-id-connect-provider --client-id-list sts.amazonaws.com \
  --url https://token.actions.githubusercontent.com
aws iam create-role --role-name larkspur-publish \
  --assume-role-policy-document file://trust.json
aws iam put-role-policy --role-name larkspur-publish --policy-name add-releases \
  --policy-document file://permissions.json
# After a correction in trust.json:
#   aws iam update-assume-role-policy --role-name larkspur-publish --policy-document file://trust.json

# The key with which the help desk signs its links
aws iam create-user --user-name larkspur-helpdesk
aws iam put-user-policy --user-name larkspur-helpdesk --policy-name read-releases \
  --policy-document file://helpdesk.json
aws iam create-access-key --user-name larkspur-helpdesk
# If that key is ever lost (the first command prints its ID, and the second ends every link that it has signed):
#   aws iam list-access-keys --user-name larkspur-helpdesk
#   aws iam delete-access-key --user-name larkspur-helpdesk --access-key-id AKIAIOSFODNN7EXAMPLE

# The store for evidence: made like the first. The same job may add to it.
aws s3api create-bucket --bucket larkspur-evidence --object-lock-enabled-for-bucket \
  --region us-east-2 --create-bucket-configuration LocationConstraint=us-east-2
aws s3api put-object-lock-configuration --bucket larkspur-evidence \
  --object-lock-configuration file://lock.json
aws s3api put-bucket-policy --bucket larkspur-evidence --policy file://policy_evidence.json
aws iam put-role-policy --role-name larkspur-publish --policy-name add-evidence \
  --policy-document file://permissions_evidence.json

# The store for builds that haven't shipped: whatever lies under candidates/ is gone after 30 days
aws s3api create-bucket --bucket larkspur-builds \
  --region us-east-2 --create-bucket-configuration LocationConstraint=us-east-2
aws s3api put-bucket-lifecycle-configuration --bucket larkspur-builds \
  --lifecycle-configuration file://expiry.json
