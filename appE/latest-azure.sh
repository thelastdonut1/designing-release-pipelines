newest="$(az storage blob list --auth-mode login --account-name larkspur \
  --container-name releases --num-results "*" --query "[].name" --output tsv |
  cut -d / -f 1 | sort -V | tail -n 1)"
if [ "$newest" = "$VERSION" ]; then
  printf '{"version": "%s"}' "$VERSION" > latest.json
  az storage blob upload --auth-mode login --account-name larkspur --overwrite \
    --container-name pointers --name latest.json --file latest.json \
    --content-cache-control max-age=300
fi
