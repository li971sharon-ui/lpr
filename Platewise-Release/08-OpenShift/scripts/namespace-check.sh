#!/usr/bin/env bash
set -euo pipefail
ns=${1:?Supply your existing namespace}
[[ "$ns" =~ ^[a-z0-9][a-z0-9-]*$ && "$ns" != default && "$ns" != openshift* && "$ns" != kube-* ]] || exit 2
oc whoami
oc whoami --show-server
echo "Read-only checks for $ns"
for r in pods deployments.apps services routes.route.openshift.io horizontalpodautoscalers.autoscaling persistentvolumeclaims resourcequotas limitranges; do
  if oc -n "$ns" auth can-i list "$r" --quiet; then
    oc -n "$ns" get "$r"
  else
    echo "No list access to $r. Ask the platform team to verify it."
  fi
done
echo 'Argo CD uses its own identity. Your account does not need namespace administrator permissions.'
