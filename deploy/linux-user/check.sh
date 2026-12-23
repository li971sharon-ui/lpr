#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
fail(){ echo "Platewise check failed. $*" >&2; exit 1; }
[[ $EUID != 0 ]] || fail 'Use your regular account.'
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'Linux x86_64 required.'
[[ $HOME == /* && $HOME != / && -w $HOME && $HOME != *:* ]] || fail 'Use a writable absolute home path without colons.'
for tool in tar gzip sha256sum df awk mktemp flock getconf mv cp mkdir rm; do
  command -v "$tool" >/dev/null || fail "Missing $tool"
done
v=$(getconf GNU_LIBC_VERSION) || fail 'Requires glibc Linux.'
[[ $v =~ ^glibc\ 2\.([0-9]+)$ && ${BASH_REMATCH[1]} -ge 28 ]] || fail 'Requires glibc 2.28 or newer.'
sha256sum --check --quiet SHA256SUMS || fail 'Kit integrity error.'
echo "Verified package on $v"
app="$HOME/.local/opt/platewise"
if [[ ${1:-} == --models ]]; then
  [[ -x $app/start.sh ]] || fail 'Run ./install.sh first.'
  exec "$app/start.sh" --models
fi
[[ $(df -Pk "$HOME" | awk 'END{print $4}') -ge 1048576 ]] || fail 'Allow 1 GiB free plus space for jobs.'
echo 'Preflight passed. Installation will test execution permissions, libraries and all models.'
