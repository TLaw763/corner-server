#!/usr/bin/env bash
# corner-server host setup: turns a fresh headless Debian 13 into a corner host.
#
#   sudo ./core/host/setup.sh                 # all steps
#   sudo ./core/host/setup.sh firewall docker  # only the named steps
#
# Steps (in order): packages, system, firewall, docker, docker-dns, tailscale.
# Optional, by name only: samba (share the media folder on the LAN, T-021).
# Every step is safe to run again. Nothing here is tied to one household or
# network: the firewall allows the private address ranges, so a machine can be
# set up in one place and moved. Narrow it with LAN_CIDRS="192.168.10.0/24".
#
# Wi-Fi to NetworkManager is separate (core/host/network-to-nm.sh) because it
# briefly drops the network.
set -euo pipefail

ALL_STEPS=(packages system firewall docker docker-dns tailscale)
LAN_CIDRS="${LAN_CIDRS:-10.0.0.0/8 172.16.0.0/12 192.168.0.0/16}"
CORNER_DATA="${CORNER_DATA:-/srv/corner}"
CORNER_MEDIA="${CORNER_MEDIA:-/srv/media}"
HOST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR=/var/log/corner
ADMIN_USER="${SUDO_USER:-}"

say() { printf '\n==> %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run with sudo"
# shellcheck source=/dev/null
. /etc/os-release
[[ "${ID:-}" == debian ]] || die "Debian only (found ${ID:-unknown})"
[[ "${VERSION_CODENAME:-}" == trixie ]] || echo "warning: tested on Debian 13 (trixie), found ${VERSION_CODENAME:-unknown}" >&2
CODENAME="$VERSION_CODENAME"

mkdir -p "$LOG_DIR"
exec > >(tee -a "$LOG_DIR/host-setup.log") 2>&1
echo "--- $(date -Is) setup.sh $*"

ensure_non_free_firmware() {
  # Debian 13 installs either the old one-line format or deb822 .sources.
  local f
  for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list; do
    [[ -f "$f" ]] || continue
    sed -i -E '/^deb(-src)? .*(deb|security)\.debian\.org/{/non-free-firmware/!s/$/ non-free-firmware/}' "$f"
  done
  f=/etc/apt/sources.list.d/debian.sources
  if [[ -f "$f" ]]; then
    sed -i -E '/^Components:/{/non-free-firmware/!s/$/ non-free-firmware/}' "$f"
  fi
}

step_packages() {
  say "packages"
  ensure_non_free_firmware
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get -y full-upgrade
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    ca-certificates curl gnupg git rsync python3 \
    htop ncdu tmux pciutils \
    avahi-daemon libnss-mdns \
    smartmontools lm-sensors \
    ufw unattended-upgrades \
    intel-microcode firmware-misc-nonfree firmware-amd-graphics
}

step_system() {
  say "system: never sleep, security updates, data folder"
  systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
  mkdir -p /etc/systemd/logind.conf.d
  cat > /etc/systemd/logind.conf.d/corner-no-sleep.conf <<'EOF'
# corner-server: headless server, never sleep or power off from a key press
[Login]
HandlePowerKey=ignore
HandleSuspendKey=ignore
HandleHibernateKey=ignore
HandleLidSwitch=ignore
IdleAction=ignore
EOF
  # takes effect at the next boot; restarting logind over SSH isn't worth the risk

  cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

  systemctl enable --now avahi-daemon

  install -d -m 0755 "$CORNER_DATA"
  if [[ -n "$ADMIN_USER" ]]; then
    chown "$ADMIN_USER:" "$CORNER_DATA"
    # Their own timers run with nobody logged in: the nightly backup (T-042).
    loginctl enable-linger "$ADMIN_USER"
  fi
  echo "data folder: $CORNER_DATA"
}

step_firewall() {
  say "firewall: deny incoming except SSH + mDNS from private ranges, all of Tailscale"
  ufw default deny incoming
  ufw default allow outgoing
  local cidr
  for cidr in $LAN_CIDRS; do
    ufw allow from "$cidr" to any port 22 proto tcp comment 'corner: SSH (LAN)'
    ufw allow from "$cidr" to any port 5353 proto udp comment 'corner: mDNS (LAN)'
  done
  ufw allow in on tailscale0 comment 'corner: Tailscale'
  ufw --force enable
  ufw status verbose
  echo "note: ports Docker publishes bypass ufw. Fine while the router forwards nothing here."
}

step_docker() {
  say "docker engine + compose (Docker's apt repo)"
  install -d -m 0755 /etc/apt/keyrings
  curl -fsSL --retry 5 --retry-delay 5 https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: $CODENAME
Components: stable
Signed-By: /etc/apt/keyrings/docker.asc
EOF
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

  install -d -m 0755 /etc/docker
  if [[ ! -f /etc/docker/daemon.json ]]; then
    cat > /etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
EOF
    systemctl restart docker
  fi
  systemctl enable --now docker

  if [[ -n "$ADMIN_USER" ]] && ! id -nG "$ADMIN_USER" | grep -qw docker; then
    usermod -aG docker "$ADMIN_USER"
    echo "added $ADMIN_USER to the docker group: log out and back in"
  fi
  docker --version
  docker compose version
}

step_docker-dns() {
  say "docker: wait for the network's DNS servers at boot"
  # A container keeps the DNS servers known when it started. On Wi-Fi, DHCP can
  # deliver them after Docker is up, leaving every container without DNS.
  install -D -m 0755 "$HOST_DIR/wait-for-dns.sh" /usr/local/lib/corner/wait-for-dns.sh
  install -d -m 0755 /etc/systemd/system/docker.service.d
  cat > /etc/systemd/system/docker.service.d/corner-wait-for-dns.conf <<'EOF'
# corner-server: containers copy the host's DNS servers when they start
[Service]
ExecStartPre=-/usr/local/lib/corner/wait-for-dns.sh
EOF
  systemctl daemon-reload
  systemctl show docker -p ExecStartPre | grep -q wait-for-dns.sh || die "docker.service didn't pick up the wait"
  echo "OK: Docker waits for DNS from the next boot on (Docker not restarted)"
}

step_tailscale() {
  say "tailscale (installed, left logged out)"
  curl -fsSL --retry 5 --retry-delay 5 "https://pkgs.tailscale.com/stable/debian/$CODENAME.noarmor.gpg" \
    -o /usr/share/keyrings/tailscale-archive-keyring.gpg
  curl -fsSL --retry 5 --retry-delay 5 "https://pkgs.tailscale.com/stable/debian/$CODENAME.tailscale-keyring.list" \
    -o /etc/apt/sources.list.d/tailscale.list
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y tailscale
  systemctl enable --now tailscaled
  echo "log in later, with the account of whoever looks after this install: sudo tailscale up"
}

step_samba() {
  say "samba: share $CORNER_MEDIA as 'media' (LAN only, sambashare members, no guests)"
  [[ -n "$ADMIN_USER" ]] || die "run with sudo from the install's user account (SUDO_USER is empty)"
  [[ -d "$CORNER_MEDIA" ]] || die "$CORNER_MEDIA doesn't exist: make it first (docs/install/03-core.md §2)"
  DEBIAN_FRONTEND=noninteractive apt-get install -y samba
  local group conf=/etc/samba/smb.conf
  group="$(id -gn "$ADMIN_USER")"
  # Keep Debian's own file once, the first time.
  [[ -f "$conf.debian" || ! -f "$conf" ]] || cp -p "$conf" "$conf.debian"
  sed -e "s|@MEDIA@|$CORNER_MEDIA|" -e "s|@USER@|$ADMIN_USER|" -e "s|@GROUP@|$group|" \
    "$HOST_DIR/smb.conf" > "$conf.new"
  testparm -s "$conf.new" >/dev/null || die "the generated smb.conf doesn't pass testparm; $conf left unchanged"
  mv "$conf.new" "$conf"
  getent group sambashare >/dev/null || groupadd --system sambashare
  usermod -aG sambashare "$ADMIN_USER"
  local cidr
  for cidr in $LAN_CIDRS; do
    ufw allow from "$cidr" to any port 445 proto tcp comment 'corner: Samba (LAN)'
  done
  systemctl disable --now nmbd 2>/dev/null || true   # no NetBIOS: SMB2 over 445 + mDNS names
  systemctl enable smbd
  systemctl restart smbd
  echo "next, set $ADMIN_USER's Samba password (asked twice, never stored in the repo):"
  echo "  sudo smbpasswd -a $ADMIN_USER"
  echo "then open smb://$(hostname).local/media in Files"
}

steps=("$@")
[[ ${#steps[@]} -gt 0 ]] || steps=("${ALL_STEPS[@]}")
for s in "${steps[@]}"; do
  declare -F "step_$s" >/dev/null || die "unknown step '$s' (steps: ${ALL_STEPS[*]} samba)"
done
for s in "${steps[@]}"; do
  "step_$s"
done

say "done: ${steps[*]}"
echo "log: $LOG_DIR/host-setup.log"
