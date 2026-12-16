# Install 01: Debian on an iMac

Installs **Debian 13 (trixie)** headless, the base every corner-server install starts from.
Written 2026-12-16 for **brook** (the owner's first install, T-007); adapted from Clarence's
guide (media-imac `docs/01-debian-install.md`, read-only source). **This wipes the internal drive.**

## Known machines
| Install | Model | CPU | Drive | Wi-Fi card | Network at install |
|---|---|---|---|---|---|
| brook | iMac11,2 (21.5" mid-2010) | Core i3 | 500 GB SSD, no externals yet | Atheros (`0x168C`, ath9k, no firmware needed) | Wi-Fi (no spare cable yet) |
| Clarence | iMac12,1 (21.5" mid-2011) | Core i5 | Crucial SSD + pool | Atheros | Ethernet, later Wi-Fi |

Check the Wi-Fi card on macOS **before wiping**: `system_profiler SPAirPortDataType | grep -i "card type"`.
`0x168C` = Atheros (installer Wi-Fi works). `0x14E4` = Broadcom (installer can't use Wi-Fi: use
Ethernet or Android USB tethering, then install the driver afterwards).

## 1. Installer image
`debian-13.8.0-amd64-netinst.iso` from https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/
(a newer 13.x point release is fine). SHA256 of 13.8.0:
```
3770c7a54890f7574a68a8b402e553806a81d6bccfb379554caad3a9a857931e  debian-13.8.0-amd64-netinst.iso
```
Fallback only if the iMac shows no "EFI Boot" option: `debian-mac-13.8.0-amd64-netinst.iso`.

## 2. Write the USB stick (on the Linux laptop)
```bash
sha256sum ~/Downloads/debian-13.8.0-amd64-netinst.iso   # must match the line above
lsblk -dno NAME,SIZE,TRAN,MODEL                          # find the stick (TRAN = usb)
sudo umount /dev/sdX* 2>/dev/null
sudo dd if=$HOME/Downloads/debian-13.8.0-amd64-netinst.iso of=/dev/sdX bs=4M status=progress oflag=sync conv=fsync
sync
```
`sdX` is the **whole stick** (`sdb`, not `sdb1`). Writing to the wrong device erases it.

## 3. Boot from the stick
1. USB keyboard plugged in. Stick in, power on, **hold Option** until the boot picker shows.
2. Pick the yellow **"EFI Boot"** drive, then **Install** (text installer).
3. Black or garbled screen: reboot, press `e` at the menu, add `nomodeset` to the `linux` line, F10.

## 4. Installer answers
| Screen | Answer |
|---|---|
| Language / location / keyboard | English, South Africa, American English (or your layout) |
| Network interface | Wi-Fi (`wlp…`) → pick the network, WPA password; or wired (`enp…`) if a cable is in |
| Hostname | the install's name (`brook`) |
| Domain name | empty |
| Root password | **empty** (your user gets `sudo`) |
| Full name / username / password | your usual username, a strong password |
| Partitioning | Guided – use entire disk → the internal SSD (**not** the USB stick) → All files in one partition → Finish → Yes |
| Scan extra media | No |
| Mirror | South Africa → `deb.debian.org`, no proxy |
| Popularity contest | No |
| Software selection | **Untick** desktop environment and GNOME; tick only **SSH server** + **standard system utilities** |
| "Force EFI removable media path" (if asked) | **Yes** |

Remove the stick when it says "Installation complete".

## 5. First boot
- Grey screen or folder with "?": hold **Option** at power-on, pick "EFI Boot".
- Log in at the keyboard, `ip -4 a`, note the address. From the laptop: `ssh <user>@<address>`
  (`brook.local` works once core/host installs avahi).
- Wi-Fi set in the installer lives in `/etc/network/interfaces` (one network only). core/host will
  move it to NetworkManager so a home network can be added (Clarence did this with `wifi-to-nm.sh`).

## 6. Next
Host setup (baseline, Docker, avahi, firewall, Tailscale logged out) comes from `core/host/`
(not built yet; see tracker). Hardware fixes for these iMacs (power-on after outage; drive-bay fan
when the original drive's sensor is missing) belong to the `imac` hardware profile.

## Notes: iMac11,2 (brook)
- Mid-2010 21.5": ATI Radeon HD 4670 GPU. Headless, so the GPU only matters for the console;
  if the screen is blank at boot, use `nomodeset` (step 3).
- SSD replaced the original drive: expect the drive-bay fan to run at full speed (no Apple
  drive temperature sensor), as on Clarence. Not verified on brook yet.
- Power-on after outage uses the same chipset bit as Clarence (`setpci -s 00:1f.0 0xa4`);
  not verified on this model yet.
