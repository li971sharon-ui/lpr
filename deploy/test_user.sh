#!/bin/bash
# For a disposable offline test container only.
set -euo pipefail
[[ $HOME == '/tmp/test home' && ! -e $HOME ]]
id
export PATH=/usr/bin:/bin
mkdir -p "$HOME"
cd /kit
./install.sh
./check.sh --models
app="$HOME/.local/opt/platewise"
data="$HOME/.local/share/platewise"
cd "$app"
./start.sh &
pid=$!
.venv/bin/python3.12 - <<'PY'
import time,urllib.request
for i in range(60):
    try:
        print(urllib.request.urlopen('http://127.0.0.1:8765/health',timeout=2).read())
        break
    except OSError:time.sleep(.5)
else:raise SystemExit('Health check failed')
from urllib.error import HTTPError
from urllib.request import urlopen,Request
from pathlib import Path
import json
base='http://127.0.0.1:8765'
assert b'/unlock' not in urlopen(base+'/',timeout=5).read()
assert json.load(urlopen(base+'/api/settings',timeout=5))['admin']
assert not (Path.home()/'.local/share/platewise/access-code.txt').exists()
try:urlopen(Request(base+'/api/watchlist',b'[]',{'Origin':'https://other.test'}),timeout=5)
except HTTPError as exc:assert exc.code==403
else:raise AssertionError('Foreign origin allowed')
print('Direct workstation launch and cross-origin rejection passed')
PY
entry="$HOME/.local/share/applications/platewise.desktop"
grep -qxF "Exec=\"$app/start.sh\" --open" "$entry"
[[ -s $app/static/platewise.png ]]
if (cd /kit && ./install.sh); then echo 'Busy update should fail'; exit 1; fi
[[ -x $app/start.sh ]]
if ./uninstall.sh; then echo 'Busy removal should fail'; exit 1; fi
kill -TERM "$pid"
wait "$pid" || [[ $? == 143 ]]
echo retained > "$data/example"
echo stale > "$app/stale"
(cd /kit && ./install.sh)
[[ ! -e $app/stale && -x $app/start.sh && $(cat "$data/example") == retained ]]
[[ -z $(find "$HOME/.local/opt" -mindepth 1 -maxdepth 1 ! -name platewise) ]]
cd "$app"
./uninstall.sh
[[ ! -e $entry && ! -e $app && $(cat "$data/example") == retained ]]
cd /kit
./install.sh
[[ $(cat "$data/example") == retained ]]
./uninstall.sh
echo 'User lifecycle passed'
