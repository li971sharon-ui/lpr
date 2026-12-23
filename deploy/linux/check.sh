#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-local}
case "$mode" in local|adfs|ldaps) ;; *) echo 'Choose local, adfs or ldaps'; exit 2;; esac
fail(){ echo "FAIL  $*" >&2; exit 1; }
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'Linux x86_64 required'
for tool in tar gzip sha256sum df awk grep install chmod; do command -v "$tool" >/dev/null || fail "Missing $tool"; done
sha256sum --check --quiet SHA256SUMS || fail 'Damaged kit'
echo 'Package integrity OK'
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock PATH=/opt/platewise-engine:$PATH
if command -v docker >/dev/null; then
  docker info >/dev/null || fail 'Start the local Docker service and run as root'
  storage=$(docker info -f '{{.DockerRootDir}}')
  [[ $(docker info -f '{{.OSType}}') == linux ]] || fail 'Linux containers required'
else
  command -v systemctl >/dev/null && [[ -d /run/systemd/system ]] || fail 'Install Docker or use systemd'
  command -v iptables >/dev/null || fail 'Host iptables required for bundled Docker'
  [[ -e /sys/fs/cgroup ]] || fail 'Enable cgroups'
  [[ ! -S /var/run/docker.sock && ! -e /opt/platewise-engine && ! -e /var/lib/docker ]] || fail 'Existing Docker state found. Restore your managed Docker installation.'
  storage=/var/lib
  echo 'Bundled Docker Engine required. Add --with-engine to install.sh.'
fi
[[ $(df -Pk "$storage" | awk 'END{print $4}') -ge 3145728 ]] || fail 'Provide 3 GiB free for installation plus job storage'
if [[ $mode != local ]]; then
  d=/etc/platewise
  files='directory.json'
  if [[ $mode == ldaps ]]; then files+=' bind.secret directory-ca.crt bridge.crt bridge-key.secret bridge-ca.crt'; else files+=' client.secret'; fi
  for f in $files; do [[ -s $d/$f ]] || fail "Provide $d/$f per OFFLINE.md"; done
  command -v setfacl >/dev/null || fail 'Host acl package required for directory secrets'
fi
if [[ ${2:-} == --models ]]; then
  docker run --pull never --rm --network none -i platewise-offline:2.2.6-local python - < offline_check.py
fi
echo "Preflight passed for $mode"
