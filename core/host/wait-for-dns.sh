#!/usr/bin/env bash
# Wait until the host has a DNS server containers can use, then exit 0.
# Runs before Docker starts (setup.sh, step docker-dns). It doesn't need the
# internet, only a non-loopback nameserver from DHCP or the network manager.
# After WAIT_SECONDS it gives up with exit 1, and Docker starts anyway.
set -u

WAIT_SECONDS="${WAIT_SECONDS:-180}"
# The second file is systemd-resolved's real server list, which Docker reads too.
RESOLV_FILES="${RESOLV_FILES:-/etc/resolv.conf /run/systemd/resolve/resolv.conf}"

has_dns() {
  local f
  for f in $RESOLV_FILES; do
    [[ -r "$f" ]] || continue
    awk '$1 == "nameserver" && $2 !~ /^(127\.|::1$)/ { found = 1 } END { exit !found }' "$f" && return 0
  done
  return 1
}

until has_dns; do
  if (( SECONDS >= WAIT_SECONDS )); then
    echo "no DNS server after ${WAIT_SECONDS}s; starting Docker anyway" >&2
    exit 1
  fi
  sleep 1
done
echo "DNS server found after ${SECONDS}s"
