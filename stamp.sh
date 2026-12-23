#!/bin/bash
# A timestamp for the signature of a list, from a public timestamp authority, with openssl and curl only.
# Then the check, against a root certificate that is found by following the links inside the answer.
set -e
printf 'a made-up signature' > SHA256SUMS.minisig2
echo '$ the three lines'
openssl ts -query -data SHA256SUMS.minisig2 -sha256 -cert -out question.tsq
curl -sS -H "Content-Type: application/timestamp-query" --data-binary @question.tsq -o SHA256SUMS.tsr http://timestamp.acs.microsoft.com
openssl ts -reply -in SHA256SUMS.tsr -text | grep -E '^(Status:|Time stamp:|TSA:)|Hash Algorithm'
ls -l question.tsq SHA256SUMS.tsr | awk '{print $5, $9}'

echo; echo '$ the certificates that came with it'
openssl ts -reply -in SHA256SUMS.tsr -token_out -out token.der 2>/dev/null
openssl pkcs7 -inform der -in token.der -print_certs -out chain.pem
grep -E '^(subject|issuer)' chain.pem
csplit -sz -f cert- chain.pem '/BEGIN CERTIFICATE/' '{*}'
next=$(for c in cert-*; do openssl x509 -in "$c" -noout -ext authorityInfoAccess 2>/dev/null; done | grep -o 'http[^ ]*\.crt' | sort -u)
for step in 1 2 3; do                       # upward, until a certificate is signed with its own key
  for link in $next; do
    curl -sS -o up.der "$link" && openssl x509 -inform der -in up.der -out "up-$step.pem" || continue
    [ "$(openssl x509 -in "up-$step.pem" -noout -subject_hash)" = "$(openssl x509 -in "up-$step.pem" -noout -issuer_hash)" ] && cp "up-$step.pem" root.pem
  done
  [ -f root.pem ] && break
  next=$(openssl x509 -in "up-$step.pem" -noout -ext authorityInfoAccess | grep -o 'http[^ ]*\.crt')
done
cat up-*.pem > between.pem
echo; echo '$ the check'
openssl x509 -in root.pem -noout -subject -dates
openssl ts -verify -data SHA256SUMS.minisig2 -in SHA256SUMS.tsr -CAfile root.pem -untrusted between.pem 2>&1 | tail -1
printf 'another one' > other
openssl ts -verify -data other -in SHA256SUMS.tsr -CAfile root.pem -untrusted between.pem 2>&1 | grep -v '^Using' | head -2 || true
openssl version
