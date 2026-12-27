#!/usr/bin/env bash
# core/host/wait-for-dns.sh against made-up resolv.conf files (T-055).
set -euo pipefail
cd "$(dirname "$0")/.."

dir="$(mktemp -d)"
trap 'rm -rf "$dir"' EXIT
echo 'nameserver 192.168.1.1' >"$dir/router"
echo 'nameserver fe80::1%eth0' >"$dir/ipv6"
echo 'nameserver 100.100.100.100' >"$dir/tailscale"
printf 'nameserver 127.0.0.1\nnameserver ::1\n' >"$dir/loopback"
echo 'nameserver 127.0.0.53' >"$dir/resolved-stub"
echo '# nameserver 192.168.1.1' >"$dir/comment"
: >"$dir/empty"

check() { # expected exit code, name, seconds to wait, files
  local want="$1" name="$2" wait="$3" got=0
  shift 3
  WAIT_SECONDS="$wait" RESOLV_FILES="$*" bash core/host/wait-for-dns.sh >/dev/null 2>&1 || got=$?
  if [[ "$got" -ne "$want" ]]; then echo "FAIL $name: exit $got, expected $want"; exit 1; fi
  echo "ok   $name"
}

for f in router ipv6 tailscale; do check 0 "$f" 0 "$dir/$f"; done
check 0 "resolved's real list behind its stub" 0 "$dir/resolved-stub" "$dir/router"
for f in loopback resolved-stub comment empty missing; do check 1 "$f gives up" 0 "$dir/$f"; done
(sleep 1; cp "$dir/router" "$dir/late") &
check 0 "a server that arrives late" 20 "$dir/late"
wait
