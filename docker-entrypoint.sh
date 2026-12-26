#!/bin/sh
# PS5 blu-point autoloader daemon.
# Needs host networking (raw sockets, link-local DHCPv6) + NET_RAW/NET_ADMIN.
#
# Configuration via environment variables (or a .env file next to compose):
#   IFACE       interface facing the PS5 (default: eth0)
#   TARGET_IP   PS5 IPv4 address (default: 10.77.0.2)
#   FIRMWARE    PS5 firmware version (default: 13.00)
#   PS5_LL      optional PS5 IPv6 link-local address prefix filter
#   ELFLDR_PORT optional elfldr port (default: 9021)
set -u

IFACE="${IFACE:-eth0}"
TARGET_IP="${TARGET_IP:-10.77.0.2}"
FIRMWARE="${FIRMWARE:-13.00}"
ELFLDR_PORT="${ELFLDR_PORT:-9021}"
PS5_LL="${PS5_LL:-}"

while true; do
  if [ -n "$PS5_LL" ]; then
    python3 -u /app/blu_autoload.py \
      --iface "$IFACE" --target-ip "$TARGET_IP" --firmware "$FIRMWARE" \
      --ps5-ll "$PS5_LL" --elfldr-port "$ELFLDR_PORT" --loop
  else
    python3 -u /app/blu_autoload.py \
      --iface "$IFACE" --target-ip "$TARGET_IP" --firmware "$FIRMWARE" \
      --elfldr-port "$ELFLDR_PORT" --loop
  fi
  sleep 10
done
