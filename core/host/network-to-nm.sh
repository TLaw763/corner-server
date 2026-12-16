#!/usr/bin/env bash
# Move networking from ifupdown (/etc/network/interfaces) to NetworkManager.
#
#   sudo ./core/host/network-to-nm.sh
#
# Why: the Debian installer writes one Wi-Fi network into /etc/network/interfaces,
# and nothing brings up Ethernet when a cable is plugged in later. NetworkManager
# keeps several Wi-Fi networks and handles Ethernet by itself.
#
# What it does:
#   1. installs network-manager (it leaves interfaces listed in
#      /etc/network/interfaces alone, so nothing changes yet);
#   2. copies the installer's Wi-Fi network into a NetworkManager profile;
#   3. backs up /etc/network/interfaces and keeps only loopback in it;
#   4. hands the interfaces to NetworkManager and waits up to 90 s for an address;
#   5. if no address comes up, puts the backup back and restarts ifupdown.
#
# Steps 3-5 run detached (systemd-run), so they finish even when the SSH session
# drops while the network restarts. Reconnect after about a minute; the address
# can change. Result and log: /var/log/corner/network-to-nm.log
#
# Add another Wi-Fi network later:
#   sudo nmcli dev wifi connect "NETWORK NAME" password "PASSWORD"
set -euo pipefail

LOG=/var/log/corner/network-to-nm.log
IFACES=/etc/network/interfaces
STATE=/var/lib/corner/network-to-nm
PROFILE=installer-wifi

die() { printf 'error: %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run with sudo"
mkdir -p /var/log/corner "$STATE"

# --- phase 2: the detached part ------------------------------------------
if [[ "${1:-}" == --switch ]]; then
  exec >>"$LOG" 2>&1
  wifi_if="$2"
  echo "--- $(date -Is) switching $wifi_if to NetworkManager"
  backup="$STATE/interfaces.before-nm"

  ifdown --force "$wifi_if" || true
  cat > "$IFACES" <<'EOF'
# Networking is managed by NetworkManager (corner-server core/host/network-to-nm.sh).
# The installer's version is kept in /var/lib/corner/network-to-nm/interfaces.before-nm
source /etc/network/interfaces.d/*

auto lo
iface lo inet loopback
EOF
  systemctl restart NetworkManager
  sleep 5
  nmcli con up "$PROFILE" ifname "$wifi_if" || true

  for _ in $(seq 1 45); do
    if ip -4 -o addr show dev "$wifi_if" | grep -q 'inet '; then
      echo "ok: $(ip -4 -o addr show dev "$wifi_if" | awk '{print $4}') on $wifi_if"
      nmcli -f NAME,TYPE,DEVICE,AUTOCONNECT con show
      echo "RESULT: switched"
      exit 0
    fi
    sleep 2
  done

  echo "no address after 90 s: restoring ifupdown"
  nmcli con down "$PROFILE" || true
  nmcli con modify "$PROFILE" connection.autoconnect no || true
  cp -a "$backup" "$IFACES"
  systemctl restart NetworkManager
  ifup "$wifi_if" || true
  ip -4 -o addr show dev "$wifi_if" || true
  echo "RESULT: rolled back"
  exit 1
fi

# --- phase 1: checks and preparation (in the foreground) ------------------
exec > >(tee -a "$LOG") 2>&1
echo "--- $(date -Is) network-to-nm.sh"

if grep -q 'managed by NetworkManager (corner-server' "$IFACES" 2>/dev/null; then
  echo "already switched: $IFACES is managed by NetworkManager"
  nmcli -f NAME,TYPE,DEVICE,AUTOCONNECT con show 2>/dev/null || true
  exit 0
fi

wifi_if=$(awk '/^[[:space:]]*iface[[:space:]]+w/ {print $2; exit}' "$IFACES")
[[ -n "$wifi_if" ]] || die "no Wi-Fi interface in $IFACES; nothing to move"

# Read the network name and key without printing them.
ssid=$(awk -v i="$wifi_if" '
  $1=="iface" {cur=$2}
  cur==i && $1=="wpa-ssid" {sub(/^[[:space:]]*wpa-ssid[[:space:]]+/, ""); print; exit}' "$IFACES")
psk=$(awk -v i="$wifi_if" '
  $1=="iface" {cur=$2}
  cur==i && $1=="wpa-psk" {sub(/^[[:space:]]*wpa-psk[[:space:]]+/, ""); print; exit}' "$IFACES")
ssid="${ssid%\"}"; ssid="${ssid#\"}"
psk="${psk%\"}"; psk="${psk#\"}"
[[ -n "$ssid" && -n "$psk" ]] || die "couldn't read wpa-ssid/wpa-psk for $wifi_if from $IFACES (open or wpa-conf networks aren't handled)"

echo "==> installing network-manager"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y network-manager

echo "==> profile '$PROFILE' for $wifi_if (network name and key copied, not shown)"
nmcli con delete "$PROFILE" >/dev/null 2>&1 || true
nmcli con add type wifi con-name "$PROFILE" ifname "$wifi_if" ssid "$ssid" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$psk" \
  connection.autoconnect yes connection.autoconnect-priority 10 >/dev/null
unset psk

cp -a "$IFACES" "$STATE/interfaces.before-nm"
chmod 600 "$STATE/interfaces.before-nm"
echo "backup: $STATE/interfaces.before-nm"

echo "==> switching in the background; the network drops for up to a minute"
systemd-run --unit=corner-network-to-nm --collect "$(readlink -f "$0")" --switch "$wifi_if"
echo "reconnect in about a minute, then check: tail -n 20 $LOG"
