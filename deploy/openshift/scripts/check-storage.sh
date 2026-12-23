#!/usr/bin/env bash
# Run only with authorized pod exec after installation and before real data.
set -euo pipefail
ns=${1:?Supply namespace}
release=${RELEASE:-platewise}
pods=$(oc -n "$ns" get pods -l "app.kubernetes.io/instance=$release,app.kubernetes.io/component=worker" --field-selector=status.phase=Running -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName --no-headers)
read -r a node <<<"$(head -1 <<<"$pods")"
b=$(awk -v node="$node" '$2!=node{print $1;exit}' <<<"$pods")
[[ -n "$a" && -n "$b" ]] || { echo 'Need two running worker pods on different nodes.'; exit 1; }
key=$(openssl rand -hex 16)
log=$(mktemp)
trap 'rm -f "$log"' EXIT
oc -n "$ns" exec "$a" -c worker -- python -u -c '
import fcntl,sys,time,pathlib
p=pathlib.Path("/data/.probe-"+sys.argv[1])
with p.open("x+") as f:
    try:
        fcntl.flock(f,fcntl.LOCK_EX)
        f.write(sys.argv[1])
        f.flush()
        print("locked")
        time.sleep(20)
    finally:
        p.unlink(missing_ok=True)
' "$key" >"$log" &
pid=$!
for i in {1..30}; do grep -q locked "$log" && break; sleep 1; done
grep -q locked "$log" || { echo 'First worker failed to lock'; exit 1; }
oc -n "$ns" exec "$b" -c worker -- python -c '
import sys,fcntl
with open("/data/.probe-"+sys.argv[1],"r+") as f:
    if f.read()!=sys.argv[1]: sys.exit("Stale or unshared data")
    try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: print("Cross-node content and lock visibility passed")
    else: sys.exit("STOP: lock exclusion failed or timed out")
' "$key"
wait "$pid"
