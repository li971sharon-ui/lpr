#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
mode=${1:-local}
./check.sh "$mode"
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock PATH=/opt/platewise-engine:$PATH
d=/etc/platewise
if [[ -f $d/mode && $(cat "$d/mode") != "$mode" ]]; then echo 'Uninstall previous profile before switching'; exit 1; fi
if ! command -v docker >/dev/null; then
  [[ ${2:-} == --with-engine ]] || { echo 'Add --with-engine to authorize installing the bundled Docker service'; exit 1; }
  install -d /opt/platewise-engine
  tar -xzf docker.tgz -C /opt/platewise-engine --strip-components=1 --no-same-owner
  install -m 644 platewise-engine.service /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable --now platewise-engine.service
  docker info >/dev/null
fi
install -d -m 700 "$d"
docker load -i app.tar.gz
./check.sh "$mode" --models
if [[ $mode == local ]]; then
  docker run --pull never -d --name platewise-workstation --label app=platewise-offline --restart unless-stopped \
    --network host --cap-drop ALL --security-opt no-new-privileges --read-only --tmpfs /tmp:mode=1777 \
    -v platewise-workstation-data:/data -e TMPDIR=/data platewise-offline:2.2.6-local
  id=platewise-workstation
else
  docker load -i directory.tar.gz
  install -m 600 deploy/* "$d/"
  install -m 755 docker-compose deploy/stack.sh "$d/"
  docker run --pull never --network none --rm --user 0 -v "$d:/site:ro" platewise-offline:2.2.6-local python -c 'import json,sys; sys.exit(json.load(open("/site/directory.json"))["mode"]!=sys.argv[1])' "$mode" || { echo 'Directory profile mismatch'; exit 1; }
  if [[ ! -f $d/.env ]]; then
    docker run --pull never --network none --rm --user 0 -v "$d:/site" platewise-offline:2.2.6-local python /site/active_directory.py /site/directory.json
  fi
  cd "$d"
  setfacl -m u:65532:r client.secret cookie.secret
  if [[ $mode == ldaps ]]; then
    setfacl -m u:1001:r dex.secret bind.secret directory-ca.crt
    setfacl -m u:65532:r bridge-ca.crt
  elif [[ -f adfs-ca.crt ]]; then setfacl -m u:65532:r adfs-ca.crt; fi
  ./stack.sh "$mode" config --quiet
  echo "$mode" > mode
  ./stack.sh "$mode" up --pull never --no-build -d
  id=$(./stack.sh "$mode" ps -q platewise)
fi
echo "$mode" > "$d/mode"
for n in {1..60}; do
  if docker exec "$id" python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/health',timeout=2)" 2>/dev/null; then
    if [[ $mode == local ]]; then echo 'Open http://127.0.0.1:8765. Use only on a dedicated workstation.'; else
      ./stack.sh "$mode" ps
      echo 'Application ready. Validate HTTPS, directory login and group denial before release.'
    fi
    exit 0
  fi
  sleep 1
done
echo "Startup failed. Inspect docker logs $id"; exit 1
