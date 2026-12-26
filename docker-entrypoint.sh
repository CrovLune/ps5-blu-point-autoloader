#!/bin/sh
# PS5 blu-point autoloader daemon.
# Needs host networking (raw sockets, link-local DHCPv6) + NET_RAW/NET_ADMIN.
#
# Configuration comes from environment variables / .env through docker-compose:
#   IFACE       interface facing the PS5 (default: eth0)
#   TARGET_IP   PS5 IPv4 address (default: 10.77.0.2)
#   FIRMWARE    PS5 firmware version (default: 13.00)
#   PS5_LL      optional PS5 IPv6 link-local address filter
#   PS5_MAC     optional PS5 MAC; derives the link-local (EUI-64)
#   ELFLDR_PORT optional elfldr port (default: 9021)
#   PAYLOAD     exploit payload (default: relapse)
#   RETRY_DELAY seconds between failed whole-cycle retries (default: 2)
# blu_autoload.py itself reads these variables (CLI flags override).
set -u

while true; do
  python3 -u /app/blu_autoload.py --loop
  rc=$?
  if [ "$rc" -eq 2 ]; then
    echo "[-] Configuration error (exit 2). Fix IFACE / TARGET_IP / FIRMWARE /"
    echo "    PS5_MAC / ELFLDR_PORT / payload files in .env, then run:"
    echo "    docker compose up -d"
    exit 2
  fi
  sleep 1
done
