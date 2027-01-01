# PS5 blu-point autoloader

Boot-to-jailbreak autoloader for PlayStation 5 using the **DHCPv6 blu-point pre-auth RCE** chain. No Y2JB, no Store tile, no manual "Test Internet Connection".

A Docker container detects when the PS5 boots, runs the full exploit chain (ASLR bypass → GOT leak → TCP pivot → KASLR leak → kernel exploit → elfldr), pushes **kstuff-ng** (FPKG patches, toggleable) followed by `autoloader.elf` (payload manager), giving you a fully ready-to-play console from cold boot.

Two kernel exploit chains are available, selectable from the web UI:
- **Wobkot** (default) — deterministic timeout-based UAF, more reliable
- **Relapse** — race-based AIO UAF, the original chain

### Fork additions

This fork adds:
- **Dual exploit chain** — switch between Wobkot (deterministic) and Relapse (race) from the UI
- **AF_PACKET raw socket** — bypasses Linux firewalls that silently drop DHCPv6 Solicits
- **Built-in DNS blocking** — bundled dnsmasq replaces nanoDNS (blocks telemetry, updates, CRL)
- **Redesigned Web UI** — config editor, DNS rules (blacklist/whitelist/redirects), live logs
- **PS5 state detection** — offline / online / jailbroken; no wasted exploit attempts
- **Post-exploit silence** — waits for reboot after exploit, no RAs sent post-success
- **Bundled kstuff-ng-p2k** — FPKG patches pushed after autoloader (toggleable from UI)
- **DNS profiles** — save/load/switch DNS configs (ships with default + block-all)
- **Quiet mode** — `--quiet` / `DEBUG=0` for clean logs

> **Authorized consoles only.** This is security research / homebrew tooling for hardware you own or are explicitly allowed to test. See [SECURITY.md](SECURITY.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Firmware support

| Firmware | Status |
|---|---|
| **2.00 – 13.60** (56 versions) | Complete offset tables and kernel exploit chains for both Wobkot and Relapse |
| **14.00** | `SCENET` userland offsets only; no kernel exploit chain |
| **14.42+** | Vulnerabilities patched |

**Hardware-verified:**

| Firmware | Result |
|---|---|
| `13.00` | Verified end-to-end (jailbreak + autoloader) |
| `13.60` | Verified end-to-end (jailbreak + kstuff + autoloader) with this fork |

If you test another firmware in `2.00–13.60`, please submit the result with the [firmware-support.yml](https://github.com/Darkatek7/ps5-blu-point-autoloader/issues/new?template=firmware-support.yml) issue template.

## Requirements

- Docker + Compose v2 on Linux (the container runs `privileged: true` with `network_mode: host`)
- PS5 and Docker host on the **same Layer-2 network segment** (same switch/VLAN or direct Ethernet)
- PS5 **DNS set to the Docker host's IP** (so the built-in dnsmasq handles DNS blocking)
- PS5 firmware in the supported range (`2.00–13.60`)

> **No router or hotspot needed.** Any Linux host (Raspberry Pi, mini-PC, NAS, or bridged Linux VM) on the same LAN works.

## Quick start

```bash
git clone https://github.com/CrovLune/ps5-blu-point-autoloader.git
cd ps5-blu-point-autoloader

cp .env.example .env
# Edit .env — required settings:
#   IFACE        = your Linux interface facing the PS5 (e.g. eth0, enp3s0)
#   TARGET_IP    = your PS5's IPv4 address
#   FIRMWARE     = your PS5 firmware (e.g. 13.60)
#   PS5_MAC      = your PS5's MAC address (recommended — prevents wasted ASLR attempts)
#   DNS_LISTEN   = your Docker host's LAN IP (e.g. 192.168.1.100)
#   WEBUI_ENABLED = 1

docker compose up -d --build
```

### PS5 network setup

1. On your PS5, go to **Settings → Network → Set Up Internet Connection**
2. Set **IP Address** to Manual, configure your PS5 IPv4 (matching `TARGET_IP` in `.env`)
3. Set **Primary DNS** to your Docker host's IP (matching `DNS_LISTEN`)
4. Leave **Secondary DNS** empty
5. **Do not** trigger "Test Internet Connection" — the autoloader detects the PS5 automatically on boot

### What happens on boot

1. PS5 powers on → sends a DHCPv6 Router Solicitation
2. The container detects it, sends a Router Advertisement, and waits for the DHCPv6 Solicit
3. The exploit chain runs automatically (~20s)
4. kstuff (FPKG patches) and autoloader.elf are pushed to the PS5
5. Payload Manager loads your payloads from `/data/pldmgr/autoload.txt`

Open `http://<docker-host>:9055` for the web UI with live logs, config editor, and DNS management.

### Configuration

`.env` controls `docker-compose.yml`:

| Variable | Default | Meaning |
|---|---|---|
| `IFACE` | `eth0` | Linux interface facing the PS5 |
| `TARGET_IP` | `10.77.0.2` | PS5 IPv4 address |
| `FIRMWARE` | `13.00` | PS5 firmware version (e.g. `13.60`) |
| `PS5_MAC` | empty | PS5 MAC address — derives link-local via EUI-64 (recommended) |
| `PS5_LL` | empty | PS5 IPv6 link-local override (auto-derived from MAC if empty) |
| `EXPLOIT_CHAIN` | `wobkot` | Kernel exploit: `wobkot` (deterministic UAF) or `relapse` (race UAF) |
| `KSTUFF_ENABLED` | `1` | Push kstuff FPKG patches: `1`/`true`/`yes` or `0`/`false`/`no` |
| `PAYLOAD` | `relapse` | Exploit payload name |
| `DNS_LISTEN` | **required** | Docker host LAN IP for DNS (e.g. `192.168.1.100`) |
| `ELFLDR_PORT` | `9021` | Payload port served by elfldr |
| `AUTO_START` | empty | Auto-start daemon on container boot (`1` = yes, `0` = wait for UI) |
| `WEBUI_ENABLED` | `0` | Enable web UI (`1`/`true`/`yes`) |
| `WEBUI_PORT` | `9055` | Web UI listen port |
| `DEBUG` | empty | Verbose exploit output (`1` = verbose) |

All settings are editable from the web UI without touching `.env`.

### Web UI

Enable with `WEBUI_ENABLED=1` in `.env`, then open `http://<docker-host>:9055`.

Features:
- **Config panel** — all settings, interface detection, firmware selection, exploit chain dropdown, kstuff toggle
- **DNS tab** — blacklist/whitelist/redirect rules with descriptions, move between lists, raw config editor, upstream DNS presets
- **DNS profiles** — save/load/switch DNS configs (ships with `default` and `block-all`)
- **Live logs** — SSE streaming with colored output (green = success, red = error)
- **Controls** — Start / Stop / Restart / Save & Restart

> **No authentication.** Keep it on a trusted LAN. Do not expose port 9055 to the internet.

### DNS blocking

The bundled dnsmasq container replaces nanoDNS. Set your PS5's Primary DNS to the Docker host's IP.

**What's blocked:** Sony telemetry, firmware updates (all regional servers), CRL revocation, commerce fingerprinting, unknown codename services.

**What's allowed:** Game art/icons, trophy UI, video trailers, connectivity checks, store distribution.

**Redirects:** Game download CDNs (`gs2`, `gst`) → `127.0.0.1` for bridge interception.

Edit rules from the web UI's DNS tab, or switch between profiles (e.g. `block-all` for total isolation).

> **Disable nanoDNS on the PS5.** Since DNS now points to this container, the nanoDNS payload on the PS5 is bypassed and should be disabled to avoid conflicts.

## How it works

1. **Router Advertisement**: the host advertises `M=1,O=1`; the PS5 sends a DHCPv6 Solicit.
2. **ASLR bypass**: oversized Advertise with `IA_NA` leaks heap metadata; the real `libSceNet` receive buffer address is derived.
3. **GOT leak**: DNS overflow + fake-chunk unlink + timer chain leaks `libSceLibcInternal` and `libkernel` bases.
4. **TCP pivot**: timer-2 ROP opens `:9020`, accepts the host, reads the KASLR chain, and pivots into it.
5. **KASLR leak**: route-socket leak sends kernel base over TCP.
6. **Kernel exploit** (selectable):
   - **Wobkot** (default): deterministic AIO multi-wait UAF → sendmsg spray → sysctl OID corruption → kernel R/W → privilege escalation → elfldr
   - **Relapse**: race-based AIO UAF → kernel R/W → privilege escalation → kexp → elfldr
7. **Autoload**: `blu_autoload.py` waits for elfldr on `9021`, pushes kstuff (if enabled) then `autoloader.elf`.

## Manual usage (without Docker)

```bash
# root required for raw sockets
sudo python3 blu_autoload.py --iface eth0 --target-ip 10.77.0.2 --firmware 13.60

# list supported firmware versions
python3 blu_autoload.py --list-firmware

# elfldr already running: only push the autoloader
sudo python3 blu_autoload.py --skip-exploit --target-ip 10.77.0.2

# push ELF files listed in autoload.txt instead of autoloader.elf
sudo python3 blu_autoload.py --iface eth0 --target-ip 10.77.0.2 \
  --use-config --config autoload.txt --payload-dir /path/to/elfs
```

## Troubleshooting

- **No Solicit / ASLR timeout**: PS5 and host must share an L2 segment. Make sure PS5 DNS points to the Docker host. Cold-boot the PS5 (rest mode resumes old sessions).
- **Black screen after exploit**: Usually DNS-related — PS5 can't resolve domains during boot. Make sure dnsmasq is running and `DNS_LISTEN` is correct.
- **One attempt per boot**: after a failed attempt, power-cycle the PS5. The autoloader waits for reboot automatically in loop mode.
- **kstuff crash**: Disable kstuff from the UI toggle and reboot. Some titles have DLC conflicts (fixed in kstuff v1.06.5+).

## Repository layout

| Path | Purpose |
|---|---|
| `blu_autoload.py` | Host glue: exploit runner, elfldr wait, payload push, `--loop`, state detection |
| `webui.py`, `webui/` | Web UI server — config editor, DNS manager, log streaming |
| `ps5-blu-point/` | Exploit chain: Relapse (race-based AIO UAF) |
| `ps5-blu-wob-point/` | Exploit chain: Wobkot (deterministic timeout UAF) |
| `dns/dnsmasq.conf` | DNS blocking rules (replaces nanoDNS) |
| `dns/profiles/` | Saved DNS profiles (`default`, `block-all`) |
| `payloads/` | Bundled payloads (kstuff-ng-p2k) |
| `Dockerfile`, `docker-compose.yml` | Container setup (privileged, host network, DNS sidecar) |
| `.env.example` | Configuration template |
| `autoloader.elf` | Default autoloader payload pushed to elfldr |
| `tests/` | Unit tests |
| `.github/` | CI workflow and issue templates |

## Credits and license

This autoloader wraps and builds on the work of others:

- **Original DHCPv6 blu-point exploit chain:** [Gl0ttis/ps5-blu-point](https://github.com/Gl0ttis/ps5-blu-point) by Gl0ttis and contributors (ASLR/GOT leak, KASLR leak, ROP chain).
- **Wobkot deterministic kernel UAF (default chain):** [mastersword64/ps5-blu-wob-point](https://github.com/mastersword64/ps5-blu-wob-point) by mastersword64 — combined DHCPv6 + Wobkot deterministic UAF chain.
- **Relapse AIO UAF / kernel R/W / wobkot:** [ufm42/wobkot](https://github.com/ufm42/wobkot) by ufm42; additional Relapse fixes by [Singh2996](https://github.com/Singh2996); testing and domain knowledge by [Dr.Yenyen](https://github.com/DrYenyen).
- **kexp kernel payload:** [ufm42/kexp](https://github.com/ufm42/kexp) by ufm42 (MIT).
- **ELF loader / payload delivery:** [ps5-payload-dev/elfldr](https://github.com/ps5-payload-dev/elfldr) (GPL-3.0).
- **Autoloader projects:** [itsPLK/ps5-unified-autoloader](https://github.com/itsPLK/ps5-unified-autoloader) (source of `autoloader.elf`, GPL-3.0) and [itsPLK/ps5-y2jb-autoloader](https://github.com/itsPLK/ps5-y2jb-autoloader) (autoload/`autoload.txt` workflow, GPL-3.0).
- **Configuration hardening:** [NotUncleBob](https://github.com/NotUncleBob) (MergeConflict) via [PR #2](https://github.com/Darkatek7/ps5-blu-point-autoloader/pull/2): env-driven defaults, `PS5_MAC` link-local derivation, config-error exit code.
- **kstuff-ng (FPKG patches):** [EchoStretch/kstuff-ng](https://github.com/EchoStretch/kstuff-ng) by EchoStretch, based on sleirsgoevy's original kstuff. This fork bundles [Pharaoh2k/kstuff-ng-p2k](https://github.com/Pharaoh2k/kstuff-ng-p2k) (GPL-3.0).
- **nanoDNS (DNS blocking rules):** [drakmor/nanoDNS](https://github.com/drakmor/nanoDNS) by drakmor — the dnsmasq rules replicate nanoDNS's blocking behavior.
- **Upstream autoloader:** [Darkatek7/ps5-blu-point-autoloader](https://github.com/Darkatek7/ps5-blu-point-autoloader) by Darkatek7.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for provenance, third-party components and their licenses. No warranty is provided and use is at your own risk. This repository does not redistribute Sony firmware binaries.
