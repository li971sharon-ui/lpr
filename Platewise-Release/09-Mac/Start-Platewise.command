#!/bin/zsh
set -eu
umask 077
cd "${0:A:h}/../.."
if [[ ! -x .venv/bin/python || ! -f server.py || ! -f models/vehicle.onnx ]]; then
  echo "Keep this launcher in the Platewise-Release/09-Mac folder inside the original Mac workspace."
  exit 1
fi
unset PLATEWISE_ADMINS PLATEWISE_ORIGIN
export PLATEWISE_DATA="$PWD"
url=http://127.0.0.1:8765
if curl --noproxy '*' -fsS --max-time 2 "$url/static/app.js" 2>/dev/null | cmp -s - static/app.js; then
  open "$url/"
  exit 0
fi
.venv/bin/python server.py &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for n in {1..60}; do
  if ! kill -0 "$pid" 2>/dev/null; then echo "Cannot start Platewise. Check for an older instance on port 8765."; exit 1; fi
  if curl --noproxy '*' -fs --max-time 2 "$url/health" >/dev/null && curl --noproxy '*' -fs --max-time 2 "$url/static/app.js" | cmp -s - static/app.js; then
    echo "Platewise is running. Leave this window open. Press Control-C to stop."
    if [[ "${1:-}" != --no-browser ]]; then open "$url/"; fi
    wait "$pid"
    exit 0
  fi
  sleep .5
done
echo "Platewise startup timed out. Check port 8765."
exit 1
