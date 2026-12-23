#!/usr/bin/env bash
set -euo pipefail
: "${PW_ARCHIVE:?Set approved local images tar path}" "${PW_SHA256:?Set independently approved SHA256}" "${PW_REGISTRY:?Set JFrog registry and repository prefix}"
[[ "$PW_REGISTRY" =~ ^[a-z0-9.-]+(:[0-9]+)?(/[a-z0-9][a-z0-9._-]*)+$ && "$PW_REGISTRY" != *example.invalid* ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
[[ "$PW_SHA256" =~ ^[0-9a-f]{64}$ && "$PW_ARCHIVE" == /* && "$(sha256sum "$PW_ARCHIVE" | cut -d' ' -f1)" == "$PW_SHA256" ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
tar -xf "$PW_ARCHIVE" -C "$work" images/app.oci.tar images/identity.oci.tar images/gateway.oci.tar images/images.tsv images/SHA256SUMS
(cd "$work/images" && sha256sum -c SHA256SUMS)
cmp images.tsv "$work/images/images.tsv"
[[ ${1:-} == publish || ${1:-} == check ]] || exit 2
if [[ "$1" == publish ]]; then
  : "${JFROG_AUTH_FILE:?Bind Jenkins secret file}"
  [[ -r "$JFROG_AUTH_FILE" ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
  mkdir -p promotion
  printf 'registry: %s\nimageDigests:\n' "$PW_REGISTRY" >promotion/images.yaml.tmp
fi
for key in app gateway identity; do
  digest=$(awk -v name="$key" '$1==name{print $3}' images.tsv)
  [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
  src="oci-archive:$work/images/$key.oci.tar:$key"
  [[ "sha256:$(skopeo inspect --raw "$src" | sha256sum | cut -d' ' -f1)" == "$digest" ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
  if [[ "$1" == publish ]]; then
    dst="docker://$PW_REGISTRY/$key"
    skopeo copy --dest-authfile "$JFROG_AUTH_FILE" --preserve-digests "$src" "$dst:release-${digest:7:12}"
    [[ "sha256:$(skopeo inspect --authfile "$JFROG_AUTH_FILE" --raw "$dst@$digest" | sha256sum | cut -d' ' -f1)" == "$digest" ]] || { echo "Validation failed at line $LINENO. Check paths, permissions and digests." >&2; exit 1; }
    printf '  %s: %s\n' "$key" "$digest" >>promotion/images.yaml.tmp
  fi
done
if [[ "$1" == publish ]]; then mv promotion/images.yaml.tmp promotion/images.yaml; fi
