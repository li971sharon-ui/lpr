#!/bin/bash
# Report every Platewise prerequisite. Installs nothing. Exits 1 if any required item fails.
set -uo pipefail
umask 077
cd "$(dirname "$0")" || exit 1
app="$HOME/.local/opt/platewise"
if [[ ${1:-} == --models ]]; then
  [[ -x $app/start.sh ]] || { echo 'Run ./install.sh first.' >&2; exit 1; }
  exec "$app/start.sh" --models
fi
bad=0
ok(){ echo "[ OK ] $*"; }
warn(){ echo "[WARN] $*"; }
fail(){ echo "[FAIL] $*"; bad=$((bad+1)); }
echo 'Platewise prerequisites'

if [[ $EUID != 0 ]]; then ok 'Regular user account'; else fail 'Running as root. Use your regular account, without sudo.'; fi
system=$(uname -sm)
if [[ $system == 'Linux x86_64' ]]; then ok "$system"; else fail "Found $system. Linux x86_64 is required."; fi

minor=0
v=$(getconf GNU_LIBC_VERSION 2>/dev/null) || v='no glibc'
if [[ $v =~ ^glibc\ 2\.([0-9]+) ]]; then minor=${BASH_REMATCH[1]}; fi
if (( minor >= 28 )); then ok "$v"; else fail "Found $v. glibc 2.28 or newer is required."; fi
if (( minor >= 28 && minor < 36 )); then
  # The bundled copies need glibc 2.36, so older systems use their own.
  libs=$(PATH="$PATH:/sbin:/usr/sbin" ldconfig -p 2>/dev/null) || libs=
  for lib in libstdc++.so.6 libgcc_s.so.1 libz.so.1; do
    if [[ $libs == *"$lib "*x86-64* ]]; then ok "System library $lib"; else fail "Missing system library $lib"; fi
  done
fi

missing=
for tool in tar gzip sha256sum df awk mktemp flock setsid grep getconf mv cp mkdir chmod rm; do
  command -v "$tool" >/dev/null || missing+=" $tool"
done
if [[ -z $missing ]]; then ok 'Required system tools'; else fail "Missing tools:$missing"; fi

if [[ $HOME == /* && $HOME != / && -d $HOME && -w $HOME && $HOME != *:* ]]; then
  ok "Writable home folder $HOME"
  if probe=$(mktemp "$HOME/.platewise-check.XXXXXXXX" 2>/dev/null); then
    printf '#!/bin/sh\nexit 0\n' > "$probe"
    chmod 700 "$probe"
    if "$probe" 2>/dev/null; then ok 'Programs can run from the home folder'; else fail 'Programs cannot run from the home folder. Ask IT about execution policy.'; fi
    rm -f -- "$probe"
  else
    fail 'Cannot create files in the home folder.'
  fi
  free=$(df -Pk "$HOME" | awk 'END{print $4}')
  if [[ $free =~ ^[0-9]+$ ]] && (( free >= 1048576 )); then ok "Free space $((free/1024)) MiB"; else fail "Free space $(( ${free:-0}/1024 )) MiB. At least 1024 MiB is required, plus space for jobs."; fi
else
  fail "Home folder $HOME must be a writable absolute path without colons."
fi

if (exec 3<>/dev/tcp/127.0.0.1/8765) 2>/dev/null; then
  warn 'Port 8765 is in use. Stop Platewise or the other program before starting.'
else
  ok 'Port 8765 is free'
fi
if command -v xdg-open >/dev/null; then ok 'Desktop browser launcher'; else warn 'xdg-open not found. Open http://127.0.0.1:8765 in a browser yourself.'; fi
if [[ -f $app/VERSION ]]; then ok "Platewise v$(cat "$app/VERSION") is installed. install.sh will update it."; fi

if [[ ! -f SHA256SUMS ]]; then fail 'SHA256SUMS is missing. Extract the complete package again.'
elif damaged=$(sha256sum --check --quiet SHA256SUMS 2>&1); then ok 'Package files are intact'
else fail "Package files are damaged or missing. Copy the package again."; echo "$damaged"; fi

if (( bad )); then echo "Not ready. Fix $bad item(s) marked FAIL."; exit 1; fi
echo 'Ready to install. Run ./install.sh'
