#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID != 0 && $HOME == /* && $HOME != / ]] || exit 1
cd "$(dirname "$0")"
unset PYTHONPATH PYTHONHOME PLATEWISE_ORIGIN PLATEWISE_ADMINS
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
v=$(getconf GNU_LIBC_VERSION)
if [[ $v =~ ^glibc\ 2\.([0-9]+)$ && ${BASH_REMATCH[1]} -ge 36 ]]; then
  export LD_LIBRARY_PATH="$PWD/support${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
exec 9<start.sh
flock -sn 9 || exit 1
py="$PWD/.venv/bin/python3.12"
if [[ ${1:-} == --models ]]; then exec "$py" offline_check.py; fi
export PLATEWISE_DATA="$HOME/.local/share/platewise"
mkdir -p "$PLATEWISE_DATA"
chmod 700 "$PLATEWISE_DATA"
export TMPDIR="$PLATEWISE_DATA"
echo 'Open http://127.0.0.1:8765 on this workstation. Press Ctrl+C to stop.'
exec "$py" server.py
