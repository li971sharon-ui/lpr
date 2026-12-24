#!/bin/bash
# Install or update Platewise for the current user. No root or network needed.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ $# == 0 ]] || { echo 'User installation supports only the local workstation.'; exit 2; }
bash ./check.sh
base="$HOME/.local/opt"
app="$base/platewise"
backup=
tmp=
mkdir -p "$base"
if [[ -e $app || -L $app ]]; then
  [[ -d $app && ! -L $app && -O $app && -f $app/start.sh && -f $app/.platewise-release && $(cat "$app/.platewise-release") == platewise-linux-user-v1 ]] || {
    echo "$app exists but is not a Platewise installation. Move it away and retry."; exit 1; }
  # Hold the old copy's lock so it cannot start while it is being replaced.
  exec 8<"$app/start.sh"
  flock -xn 8 || { echo 'Platewise is running. Stop it with Ctrl+C, then run this installer again.'; exit 1; }
  backup="$base/.platewise-old.$$"
  echo "Updating v$(cat "$app/VERSION" 2>/dev/null || echo unknown) to v$(cat VERSION). Your jobs stay in place."
fi
cleanup(){
  if [[ -n $backup && -d $backup && ! -e $app ]]; then
    mv -T "$backup" "$app" && echo 'Restored the previous installation.'
  fi
  if [[ -n $tmp ]]; then rm -rf -- "$tmp"; fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
tmp=$(mktemp -d "$base/.platewise.XXXXXXXX")
tar --no-same-owner -xzf runtime.tar.gz -C "$tmp"
cp VERSION start.sh uninstall.sh "$tmp/"
chmod 700 "$tmp/start.sh" "$tmp/uninstall.sh"
"$tmp/start.sh" --models || { echo 'Check whether home permits execution and inspect any library errors above.'; exit 1; }
echo 'platewise-linux-user-v1' > "$tmp/.platewise-release"
if [[ -n $backup ]]; then mv -T "$app" "$backup"; fi
mv -Tn "$tmp" "$app"
[[ ! -d $tmp ]] || { echo 'Concurrent install detected.'; exit 1; }
trap - EXIT HUP INT TERM
if [[ -n $backup ]]; then rm -rf -- "$backup" || echo "Could not remove the previous copy at $backup"; fi

# The menu entry is a convenience. A failure here leaves a working installation.
menu(){
  local dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications" exe="$app/start.sh" icon="$app/static/platewise.png" bs='\' c
  local entry="$dir/platewise.desktop"
  if [[ -e $entry || -L $entry ]]; then
    grep -qx 'X-Platewise-Managed=true' "$entry" || return 1
  fi
  # Quote for Exec, then escape backslashes again for the desktop file string.
  for c in "$bs" '"' '`' '$'; do exe=${exe//"$c"/"$bs$c"}; done
  exe=${exe//"$bs"/"$bs$bs"}
  exe=${exe//%/%%}
  icon=${icon//"$bs"/"$bs$bs"}
  mkdir -p "$dir" || return 1
  printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Platewise' \
    'Comment=Review license plates on this computer' "Exec=\"$exe\" --open" "Icon=$icon" \
    'Terminal=true' 'Categories=Graphics;' 'X-Platewise-Managed=true' > "$entry.new" || return 1
  mv -f "$entry.new" "$entry" || return 1
  if command -v update-desktop-database >/dev/null; then update-desktop-database "$dir" 2>/dev/null || true; fi
}
if menu; then echo 'Added Platewise to the applications menu.'; else echo 'Could not add a menu entry. Use the start command below.'; fi
echo "Installed Platewise v$(cat VERSION). Start with \"$app/start.sh\""
