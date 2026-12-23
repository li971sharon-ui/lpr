#!/bin/bash
set -eu
cd /etc/platewise
mode=$1
shift
args=(-p platewise --env-file .env -f compose.yml)
if [[ $mode == ldaps ]]; then args+=(-f ldaps.yml); elif [[ -f adfs-ca.crt ]]; then args+=(-f adfs-ca.yml); fi
exec ./docker-compose "${args[@]}" "$@"
