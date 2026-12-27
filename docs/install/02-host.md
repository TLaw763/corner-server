# Install 02: host setup

After [01-debian](01-debian.md). Turns the fresh Debian into a corner host: packages, never-sleep,
security updates, avahi (`<name>.local`), firewall, Docker, Tailscale (logged out), the
`/srv/corner` data folder (D-003), NetworkManager, and the iMac hardware profile.

**Every `sudo` command is run by the owner** (rule from 2026-12-16, `context/working-rules.md`).
The assistant copies the files over as the normal user and hands over the commands.

## 1. Copy the repo's host files to the machine (laptop, no sudo)
```bash
cd ~/Documents/[01]code-projects/corner-server
tar -cf - core hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
```
(A fresh Debian has no rsync. Later the `corner` CLI does this; for now a plain copy. Private repo, so no `git clone` on the box.)

## 2. Host setup (laptop terminal, asks for the sudo password)
```bash
ssh -t brook sudo corner-server/core/host/setup.sh
```
Runs `packages system firewall docker docker-dns tailscale` in order; each is safe to repeat. Run one
step again with e.g. `ssh -t brook sudo corner-server/core/host/setup.sh docker`.
Success ends with `==> done: packages system firewall docker docker-dns tailscale`. Log:
`/var/log/corner/host-setup.log`. Then log out and back in (docker group).

`docker-dns` makes Docker wait at boot (up to 3 minutes) until the network has given the host a DNS
server; without it, containers can start with no working DNS after a reboot. Check after a reboot:
`ssh brook docker exec corner-seerr-1 grep ExtServers /etc/resolv.conf` shows the router,
or `100.100.100.100` if Tailscale handles this machine's DNS. `127.0.0.1` means the wait didn't work.

Checks (no sudo):
```bash
ssh brook 'docker run --rm hello-world; systemctl is-enabled sleep.target; systemctl is-active avahi-daemon tailscaled'
ping -c1 brook.local
```
Expect `Hello from Docker!`, `masked`, `active active`, and a reply from `brook.local`.

## 3. Wi-Fi to NetworkManager
```bash
ssh -t brook sudo corner-server/core/host/network-to-nm.sh
```
The network drops for up to a minute. If no address comes up within 90 s it restores the
installer's setup. Reconnect, then `ssh brook tail -n 20 /var/log/corner/network-to-nm.log`
and look for `RESULT: switched`. Ethernet then works by just plugging in a cable.

## 4. Hardware profile (iMac11,x / iMac12,x)
```bash
ssh -t brook sudo corner-server/hardware/imac/setup.sh
```
Success: `OK: screen blanks after 60s idle (0 = never)` and `OK: will power on after a power cut`.
- **Screen blank** (as on Clarence): the console screen turns off after 60 s idle, now and after
  every reboot (`consoleblank=` through `/etc/default/grub.d/corner-consoleblank.cfg`). A different
  delay: `ssh -t brook sudo BLANK_SECONDS=300 corner-server/hardware/imac/setup.sh`. Check after a
  reboot: `ssh brook cat /sys/module/kernel/parameters/consoleblank` prints `60`.
- **Power on after outage.** Real test (owner, at the machine): pull the plug while it runs,
  wait 10 s, plug back in; it should start by itself.
- `--remove` undoes both.

## 5. Tailscale login (later, owner's account)
`ssh -t brook sudo tailscale up`, open the link, approve; in the admin console disable key expiry.

## Next
[03-core](03-core.md): start the core services with `corner up`.
