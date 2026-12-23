#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
if [ "$(uname)" = Linux ]; then
  export PLATEWISE_DATA="${PLATEWISE_DATA:-${XDG_DATA_HOME:-$HOME/.local/share}/platewise}"
fi
exec .venv/bin/python server.py
