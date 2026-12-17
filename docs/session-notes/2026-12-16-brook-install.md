# Session notes: 2026-12-16 brook install

Moved from `context/SESSION-HANDOFF.md` on 2026-12-17.

## 2026-12-16: brook install (fedora)

**Shipped**
- `cbff7ac` (main): T-007 brook chosen, `docs/install/01-debian.md`.
- PR #1 `feat/T-011-core-host`: `core/host/setup.sh`, `core/host/network-to-nm.sh`, `hardware/imac/setup.sh`, `docs/install/02-host.md`, CI shell job (bash -n + `shellcheck -S warning`), R-006, brook in `context/environment.md`. CI green; owner merged 2026-12-16 19:37 UTC as `331a751`.

**Verified**
- Debian 13 installed on brook (iMac11,2, Wi-Fi 192.168.10.123), `ssh brook` with key `~/.ssh/id_ed25519_brook`, user `enigmic`.
- setup.sh all steps on brook (owner ran it): log ends `done`, no errors; `Hello from Docker!` (Docker 29.10.2, Compose v5.8.1); sleep.target masked; avahi/docker/tailscaled active; ufw active with SSH+mDNS from private ranges; `brook.local` resolves from the laptop; `/srv/corner` owned by enigmic; Tailscale 1.106.6 logged out.
- hardware/imac on brook: service enabled, last run `Result=success`.

**Not verified**
- Register 0xA4 value read back (needs root; the script checks it and fails otherwise) and the real pull-the-plug test.
- network-to-nm.sh never run (T-012, owner waits for a cable).

**Owner decisions**
- D-011: "implement the corner implementation on the i3 imac"; "The device can be called brook"; Wi-Fi for now ("can we use wifi for now?").
- R-006: "All sudo commands need to go through me, ALWAYS".
- T-012: "hold off on 1 until i get a cable".
- ADR-0003: "Approve"; root steps: "Show me the command" (D-018). Drive for media: "I'll manage that".
- brook downloads route (A: wait for modules, B: by-hand stack now, adopt later) offered; owner said "Lets review ADR-0003 first then" — not decided, ask before T-004 if it matters.

**Also this session**
- ADR-0003 walked through and Accepted; D-018 recorded (`9e0b20e`).
- `http://brook.local` "unreachable" in the browser: expected, nothing listens but SSH until the hub exists (checked: only :22, no containers).

**Notes**
- brook fans idle at ~1000-1200 RPM: no fan fix needed (unlike Clarence).
- Fresh Debian has no rsync: files go over with `tar | ssh` (install 02 §1).
