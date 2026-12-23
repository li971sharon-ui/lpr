#!/bin/bash
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock PATH=/opt/platewise-engine:$PATH
cd /etc/platewise
mode=$(cat mode)
case "$mode" in
local)
  [[ $(docker inspect -f '{{index .Config.Labels "app"}}' platewise-workstation) == platewise-offline ]]
  docker stop -t 60 platewise-workstation
  docker rm platewise-workstation ;;
ldaps|adfs)
  ./stack.sh "$mode" down
  rm -f docker-compose stack.sh compose.yml ldaps.yml adfs-ca.yml active_directory.py ;;
*) exit 1 ;;
esac
rm -f mode
docker image rm platewise-offline:2.2.6-local || echo 'App image still referenced or absent'
echo 'Platewise removed. Data volumes, site configuration and shared dependencies retained.'
