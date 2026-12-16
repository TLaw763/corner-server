#!/usr/bin/env bash
# Hardware profile for Intel iMacs (2010-2011: iMac11,x / iMac12,x) running corner-server.
#
#   sudo ./hardware/imac/setup.sh             # install
#   sudo ./hardware/imac/setup.sh --remove    # undo
#
# power-on-after-outage: macOS's "Start up automatically after a power failure"
# is bit 0 (AFTERG3_EN) of register 0xA4 in the Intel LPC bridge at 00:1f.0.
# Set = stay off after power returns. The firmware can set it again, so a small
# service clears it at every boot. Check: `sudo setpci -s 00:1f.0 0xa4.b` gives
# an even number when the machine will power on by itself.
#
# screen blank: the console stays lit forever on a headless server. As on
# Clarence, the kernel's consoleblank= turns the screen off after
# BLANK_SECONDS idle (default 60; 0 = never), set through a GRUB drop-in so
# /etc/default/grub stays untouched. Also applied on tty1 now, no reboot needed.
# Any key on a keyboard attached to the iMac wakes it.
#
#   sudo BLANK_SECONDS=300 ./hardware/imac/setup.sh   # 5 minutes instead
#
# Fan control is not here: it's only needed when the drive-bay fan runs flat out
# (original drive replaced, no Apple temperature sensor). Check with
# `cat /sys/devices/platform/applesmc.768/fan*_input` first.
set -euo pipefail

UNIT=corner-power-on-after-outage.service
GRUB_DROPIN=/etc/default/grub.d/corner-consoleblank.cfg
BLANK_SECONDS=${BLANK_SECONDS:-60}
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run with sudo"

if [[ "${1:-}" == --remove ]]; then
  systemctl disable --now "$UNIT" 2>/dev/null || true
  rm -f "/etc/systemd/system/$UNIT"
  systemctl daemon-reload
  echo "removed $UNIT (the register keeps its value until the next firmware reset)"
  if [[ -f $GRUB_DROPIN ]]; then
    rm -f "$GRUB_DROPIN"
    update-grub
    setterm --term linux --blank 0 --powerdown 0 </dev/tty1 >/dev/tty1 2>/dev/null || true
    echo "removed screen blank (the screen stays on from now)"
  fi
  exit 0
fi

model=$(cat /sys/class/dmi/id/product_name 2>/dev/null || echo unknown)
case "$model" in
  iMac11,*|iMac12,*) ;;
  *) die "untested model '$model' (this profile covers iMac11,x and iMac12,x)" ;;
esac
lspci -s 00:1f.0 -n | grep -q '0601' || die "no Intel LPC bridge at 00:1f.0"
command -v setpci >/dev/null || die "setpci missing: apt-get install pciutils"
[[ $BLANK_SECONDS =~ ^[0-9]+$ ]] || die "BLANK_SECONDS must be a whole number of seconds"

# --- screen blank ---
mkdir -p "$(dirname "$GRUB_DROPIN")"
printf '%s\n' \
  "# corner-server hardware/imac: blank the console after ${BLANK_SECONDS}s idle (0 = never)." \
  "GRUB_CMDLINE_LINUX_DEFAULT=\"\$GRUB_CMDLINE_LINUX_DEFAULT consoleblank=${BLANK_SECONDS}\"" \
  > "$GRUB_DROPIN"
update-grub
grep -q "consoleblank=${BLANK_SECONDS}" /boot/grub/grub.cfg \
  || die "consoleblank=${BLANK_SECONDS} missing from /boot/grub/grub.cfg after update-grub"
# setterm counts whole minutes; the kernel setting is exact from the next boot.
minutes=$(( (BLANK_SECONDS + 59) / 60 ))
setterm --term linux --blank "$minutes" --powerdown "$minutes" </dev/tty1 >/dev/tty1 \
  || echo "note: couldn't apply on tty1 now; it takes effect at the next reboot"
echo "OK: screen blanks after ${BLANK_SECONDS}s idle (0 = never)"

# --- power on after outage ---

cat > "/etc/systemd/system/$UNIT" <<'EOF'
[Unit]
Description=corner-server: power on automatically after a power cut (iMac LPC AFTERG3_EN)

[Service]
Type=oneshot
ExecStart=/usr/bin/setpci -s 00:1f.0 0xa4.b=00:01

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now "$UNIT"

value=$(setpci -s 00:1f.0 0xa4.b)
echo "model: $model, register 0xa4 = $value"
if (( 16#$value % 2 == 0 )); then
  echo "OK: will power on after a power cut"
else
  die "bit 0 still set; the service didn't take"
fi
