# PS5 Autoloader — ZEUS Setup Guide

## Requirements

- ZEUS (or any Linux host) with Docker on the same LAN as the PS5
- PS5 firmware 2.00–13.60
- PS5 connected via Ethernet to the same switch/VLAN as ZEUS

## Network Configuration

### PS5 Settings

Settings → Network → Set Up Internet Connection → Manual:
- **IP Address:** 192.168.50.91 (or your chosen static IP)
- **Subnet Mask:** 255.255.255.0
- **Default Gateway:** 192.168.50.1 (your router)
- **Primary DNS:** 192.168.50.79 (ZEUS — serves nanoDNS-equivalent blocking)
- **Secondary DNS:** 1.1.1.1

### ZEUS

ZEUS runs two containers:
1. **ps5-autoload** — the exploit chain + autoloader
2. **ps5-dns** — dnsmasq with nanoDNS-equivalent blocking rules

## Deployment

```bash
cd ~/ps5-blu-point-autoloader

# Configure
cp .env.example .env
# Edit .env:
#   IFACE=USB-C-LAN        (your LAN interface)
#   TARGET_IP=192.168.50.91 (PS5 static IP)
#   FIRMWARE=13.60          (PS5 firmware version)
#   PS5_MAC=78:C8:81:E4:9C:A9  (PS5 MAC address)
#   WEBUI_ENABLED=1
#   DNS_LISTEN=192.168.50.79

# Deploy
docker compose up -d --build
```

## How It Works

1. The autoloader watches for the PS5's MAC address on the network using raw `AF_PACKET` sockets (bypasses Linux firewall)
2. When the PS5 boots, it sends ARP/Router Solicitations → autoloader responds with a targeted Router Advertisement
3. PS5 sends a DHCPv6 Solicit → autoloader runs the full exploit chain (ASLR bypass → GOT leak → ROP → TCP pivot → KASLR → Relapse → elfldr)
4. After success, autoloader pushes `autoloader.elf` to elfldr on port 9021
5. PS5's payload manager loads payloads from `/data/pldmgr/autoload.txt`
6. Autoloader goes silent (no RAs) and waits for the PS5 to reboot before the next cycle

## Web UI

Access at `http://192.168.50.79:9055`:
- Start/Stop/Restart the exploit loop
- Configure interface, PS5 IP, firmware, MAC
- Edit DNS blocking rules (blocked domains, exceptions, upstream DNS)
- Live SSE log streaming

## DNS

The bundled dnsmasq container (`ps5-dns`) replaces nanoDNS entirely:
- Blocks `*.playstation.com`, `*.playstation.net`, `*.psndl.net` → 0.0.0.0
- Exceptions: `feature.api.playstation.com`, `*.stun.playstation.net`, `ena.net.playstation.net`, `post.net.playstation.net`
- Forwards everything else to 1.1.1.1 / 8.8.8.8
- Rules are editable from the web UI (DNS Rules tab)

**Important:** Since the PS5's DNS now points to ZEUS, the nanoDNS payload on the PS5 is redundant and should be **disabled**. Remove `local/nanodns` from `/data/pldmgr/autoload.txt` on the PS5 to avoid conflicts. ZEUS handles all DNS blocking — both during boot and after jailbreak.

## Firewall Notes

The autoloader uses `AF_PACKET` raw sockets to capture DHCPv6 Solicits, bypassing Linux `ip6tables`/UFW which silently drops multicast UDP to port 547. No firewall rules needed for the exploit itself.

For the Web UI and DNS, add UFW rules:
```bash
sudo ufw allow from 192.168.50.0/24 to any port 9055 proto tcp comment "PS5 Autoloader Web UI"
sudo ufw allow from 192.168.50.0/24 to any port 53 proto udp comment "DNS for PS5"
```

## Homepage Integration

Add to Homepage's `services.yaml`:
```yaml
- PS5 Autoloader:
    href: http://192.168.50.79:9055
    ping: http://192.168.50.79:9055
    description: Boot-to-jailbreak autoloader (blu-point DHCPv6 chain).
    icon: playstation.svg
    container: ps5-autoload
    server: docker
```
