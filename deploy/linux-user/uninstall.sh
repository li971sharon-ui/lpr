#!/bin/bash
set -euo pipefail
[[ $EUID != 0 && $HOME == /* && $HOME != / ]] || exit 1
app="$HOME/.local/opt/platewise"
[[ -d $app && ! -L $app && -O $app && -f $app/.platewise-release && $(cat "$app/.platewise-release") == platewise-linux-user-v1 ]] || {
  echo 'No managed user installation found.'; exit 1;
}
exec 9<"$app/start.sh"
flock -xn 9 || { echo 'Stop Platewise first with Ctrl+C.'; exit 1; }
cd "$HOME"
rm -rf -- "$app"
echo "Application removed. Data retained at $HOME/.local/share/platewise"
