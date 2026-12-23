#!/usr/bin/env bash
set -euo pipefail
ns=${1:?Supply the dedicated namespace}
client=${2:?Supply the path of the OIDC client secret file}
name=${3:-platewise-oidc}
[[ -s "$client" ]] || { echo 'Empty client secret' >&2; exit 1; }
[[ $(wc -l < "$client") -eq 0 ]] || { echo 'Remove newlines from the client secret file' >&2; exit 1; }
umask 077
dir=$(mktemp -d)
trap 'rm -f "$dir/cookie"; rmdir "$dir"' EXIT
openssl rand -hex 16 | tr -d '\n' > "$dir/cookie"
oc -n "$ns" create secret generic "$name" --from-file=client="$client" --from-file=cookie="$dir/cookie"
