#!/usr/bin/env bash
set -euo pipefail
helm lint --strict chart
helm template platewise chart >/dev/null
helm template platewise chart --set web.autoscaling=false --set worker.autoscaling=false >/dev/null
if [[ ! -f chart/images.yaml && ! -f chart/site.yaml && "$1" == validate ]]; then
  echo 'Bootstrap only. Supply both production values files before registration.'
  exit 0
fi
[[ -s chart/site.yaml && -s chart/images.yaml ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
values=(-f chart/site.yaml -f chart/images.yaml)
helm lint --strict chart "${values[@]}"
manifest=$(helm template platewise chart "${values[@]}")
if grep -Eq 'example[.]invalid|192[.]0[.]2[.]20/32|CHANGE_ME' <<<"$manifest"; then
  echo 'Replace site placeholders'; exit 1
fi
registry=$(awk '$1=="registry:"{print $2}' chart/images.yaml)
[[ "$registry" =~ ^[a-z0-9.-]+(:[0-9]+)?(/[a-z0-9][a-z0-9._-]*)+$ ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
if [[ "$1" == registry ]]; then
  : "${APPROVED_REGISTRY:?Set protected JFrog prefix}" "${JFROG_AUTH_FILE:?Set read-only File variable}"
  [[ "$registry" == "$APPROVED_REGISTRY" && -r "$JFROG_AUTH_FILE" ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
fi
for key in app gateway identity; do
  digest=$(awk -v k="$key" '$1==k{print $3}' images.tsv)
  [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
  grep -Fq "image: \"$registry/$key@$digest\"" <<<"$manifest"
  grep -Fxq "  $key: $digest" chart/images.yaml
  if [[ "$1" == registry ]]; then
    actual=$(skopeo inspect --authfile "$JFROG_AUTH_FILE" --raw "docker://$registry/$key@$digest" | sha256sum | cut -d' ' -f1)
    [[ "sha256:$actual" == "$digest" ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
    echo "Verified $key@$digest"
  fi
done
