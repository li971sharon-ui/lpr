#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ $# == 0 ]] || { echo 'User installation supports only the local workstation.'; exit 2; }
bash ./check.sh
base="$HOME/.local/opt"
app="$base/platewise"
mkdir -p "$base"
[[ ! -e $app && ! -L $app ]] || { echo 'Already installed. Stop and uninstall the previous copy first.'; exit 1; }
tmp=$(mktemp -d "$base/.platewise.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
tar --no-same-owner -xzf runtime.tar.gz -C "$tmp"
cp VERSION start.sh uninstall.sh "$tmp/"
chmod 700 "$tmp/start.sh" "$tmp/uninstall.sh"
"$tmp/start.sh" --models || { echo 'Check whether home permits execution and inspect any library errors above.'; exit 1; }
echo 'platewise-linux-user-v1' > "$tmp/.platewise-release"
mv -Tn "$tmp" "$app"
[[ ! -d $tmp ]] || { echo 'Concurrent install detected.'; exit 1; }
trap - EXIT
echo "Installed Platewise v$(cat VERSION). Start with \"$app/start.sh\""
